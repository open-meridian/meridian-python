"""open-meridian 0.39.0 to 0.40.0: breaking, with no contract change.

Nothing is rewritten. Whether an ID a plugin reports is the venue's or one
it derives, the finality level a fact's key carries, what a test means to
read and how a venue's time is read are each the plugin's own. Each place
is named by hand:

- `own-fill-ids`: `report_execution` given a `venue_execution_id` and no
  `execution_id_source`, outside the tests;
- `fact-key-form`: an `idempotency_key` -- a call's keyword, a dict's
  entry, or a comparison with one read -- written `fill:` with no level
  after it, or `bust:`;
- `venue-time-nanoseconds`: the SDK's `VenueOrder` given an `updated_at`
  that calls something, none of it the SDK's `moment`, outside the tests;
- `report-fill-source`: the SDK's `report_fill` called with no
  `execution_id_source`, outside the tests;
- `fill-id-pinned`: in a test, a comparison reading a `venue_execution_id`
  against a literal in the `Trader`'s earlier form, `<order>:<quantity>`
  (`:busted` after it for a bust).

migration.toml, beside this, records the rules.
"""

from __future__ import annotations

import re

import libcst as cst
from libcst.metadata import MetadataWrapper, PositionProvider

from .. import Finding, Rewritten
from .._cst import Imports, dotted, imports_of, is_test, line_of, literal

OWN_IDS = "own-fill-ids"
KEY_FORM = "fact-key-form"
NANOSECONDS = "venue-time-nanoseconds"
PACKAGE_SOURCE = "report-fill-source"
PINNED = "fill-id-pinned"

SOURCE = "execution_id_source"
KEY = "idempotency_key"
VENUE_ID = "venue_execution_id"

#: The `Trader`'s fill ID before 0.40.0, the venue's order and the quantity
#: it was filled to, a bust's with `:busted`.
_CUMULATIVE = re.compile(r"[^:\s\0]+:\d+(?:\.\d+)?(?::busted)?")
#: A fact key's level after `fill:`, digits or a value an f-string puts in.
_LEVEL = re.compile(r"(?:\d+|\0):")


def _is_sdks(node: cst.BaseExpression, name: str, imports: Imports) -> bool:
    """The SDK's `name`: imported by name, or reached through a module bound
    from the SDK (`connectivity.moment`, `packages.report_fill`)."""
    if isinstance(node, cst.Name):
        return imports.names.get(node.value) == name
    parts = (dotted(node) or "").split(".")
    if len(parts) < 2 or parts[-1] != name:
        return False
    return parts[0] in imports.modules or parts[0] in imports.names


def _called(node: cst.BaseExpression) -> str:
    """The name a call's callee ends in: `report_execution` for
    `self.report_execution`."""
    if isinstance(node, cst.Name):
        return node.value
    if isinstance(node, cst.Attribute):
        return node.attr.value
    return ""


def _old_key(node: cst.BaseExpression) -> bool:
    """A string, plain or formatted, keyed as a fact was before contract
    31: `bust:<fill>`, or `fill:<ID>` with no level after `fill:`."""
    text = literal(node)
    if text is None:
        return False
    if text.startswith("bust:"):
        return True
    return text.startswith("fill:") and not _LEVEL.match(text, len("fill:"))


def _cumulative(node: cst.BaseExpression) -> bool:
    text = literal(node)
    return text is not None and _CUMULATIVE.fullmatch(text) is not None


class _Within(cst.CSTVisitor):
    """What an expression holds: its strings, the attributes it reads and
    the callees it calls."""

    def __init__(self) -> None:
        self.strings: list[cst.BaseExpression] = []
        self.attributes: set[str] = set()
        self.callees: list[cst.BaseExpression] = []

    def visit_SimpleString(self, node: cst.SimpleString) -> None:
        self.strings.append(node)

    def visit_FormattedString(self, node: cst.FormattedString) -> bool:
        self.strings.append(node)
        return True

    def visit_ConcatenatedString(self, node: cst.ConcatenatedString) -> bool:
        self.strings.append(node)
        return False

    def visit_Attribute(self, node: cst.Attribute) -> None:
        self.attributes.add(node.attr.value)

    def visit_Call(self, node: cst.Call) -> None:
        self.callees.append(node.func)


def _within(node: cst.CSTNode) -> _Within:
    found = _Within()
    node.visit(found)
    return found


class _Found(cst.CSTVisitor):
    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self, imports: Imports, test: bool) -> None:
        self.imports = imports
        self.test = test
        self.found: set[tuple[str, int]] = set()

    def _at(self, rule: str, node: cst.CSTNode) -> None:
        self.found.add((rule, self.get_metadata(PositionProvider, node).start.line))

    def visit_Call(self, node: cst.Call) -> None:
        keywords = {arg.keyword.value: arg for arg in node.args if arg.keyword is not None}
        key = keywords.get(KEY)
        if key is not None and _old_key(key.value):
            self._at(KEY_FORM, key)
        if self.test:
            return
        spread = any(arg.star for arg in node.args)
        if (
            _called(node.func) == "report_execution"
            and VENUE_ID in keywords
            and SOURCE not in keywords
            and not spread
        ):
            self._at(OWN_IDS, node)
        if (
            _is_sdks(node.func, "report_fill", self.imports)
            and SOURCE not in keywords
            and not spread
        ):
            self._at(PACKAGE_SOURCE, node)
        if _is_sdks(node.func, "VenueOrder", self.imports) and "updated_at" in keywords:
            callees = _within(keywords["updated_at"].value).callees
            if callees and not any(_is_sdks(c, "moment", self.imports) for c in callees):
                self._at(NANOSECONDS, keywords["updated_at"])

    def visit_DictElement(self, node: cst.DictElement) -> None:
        if literal(node.key) == KEY and _old_key(node.value):
            self._at(KEY_FORM, node.value)

    def visit_Comparison(self, node: cst.Comparison) -> None:
        sides = [node.left, *(target.comparator for target in node.comparisons)]
        held = [_within(side) for side in sides]
        for n, side in enumerate(held):
            others = [s for each in held[:n] + held[n + 1 :] for s in each.strings]
            if KEY in side.attributes and any(_old_key(s) for s in others):
                self._at(KEY_FORM, node)
            if self.test and VENUE_ID in side.attributes and any(map(_cumulative, others)):
                self._at(PINNED, node)


def rewrite(path: str, text: str) -> Rewritten:
    return Rewritten(text)


def left(path: str, text: str) -> list[Finding]:
    if not path.endswith(".py"):
        return []
    if not any(
        word in text
        for word in (
            "fill:",
            "bust:",
            "report_execution",
            "report_fill",
            "updated_at",
            VENUE_ID,
        )
    ):
        return []
    try:
        module = cst.parse_module(text)
    except cst.ParserSyntaxError:
        return []
    found = _Found(imports_of(module), is_test(path))
    MetadataWrapper(module).visit(found)
    return [
        Finding(rule, path, line, line_of(text, line))
        for rule, line in sorted(found.found, key=lambda each: (each[1], each[0]))
    ]
