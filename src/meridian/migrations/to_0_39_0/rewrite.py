"""open-meridian 0.38.2 to 0.39.0: breaking, with no contract change.

Nothing is rewritten. Which asset classes a plugin reads by ticker is what
it trades; the broker's rows `listed_symbols` answers are matched to a
ticker by equality, never by a spelling, so none is written from a
`symbol_of_ticker`; and the time `connectivity.symbol_of` takes is the
send's, which only the plugin knows. Each place is named by hand:

- `ticker-asset-classes`: `ticker_venues` given as a call's keyword, or
  set in a class body, with no `ticker_asset_classes` beside it (an empty
  literal lists no venue, and is not named);
- `symbol-of-ticker`: `symbol_of_ticker` as a call's keyword, a method or
  an attribute set in a class, or an attribute set on anything;
- `symbol-of-send-time`: the SDK's `connectivity.symbol_of` called with
  fewer than three arguments and no `at_ns`.

migration.toml, beside this, records the rules.
"""

from __future__ import annotations

import libcst as cst
from libcst.metadata import MetadataWrapper, PositionProvider

from .. import Finding, Rewritten
from .._cst import Imports, dotted, imports_of, line_of

CLASSES = "ticker-asset-classes"
SPELLED = "symbol-of-ticker"
TIMED = "symbol-of-send-time"

VENUES = "ticker_venues"
ASSET_CLASSES = "ticker_asset_classes"
HOOK = "symbol_of_ticker"
SYMBOL_OF = "symbol_of"


def _empty(node: cst.BaseExpression) -> bool:
    return isinstance(node, cst.Tuple | cst.List) and not node.elements


def _assigned(statement: cst.BaseSmallStatement) -> list[tuple[str, cst.CSTNode]]:
    """The names a class body's statement sets, each with its target."""
    if isinstance(statement, cst.Assign):
        return [
            (target.target.value, target.target)
            for target in statement.targets
            if isinstance(target.target, cst.Name)
        ]
    if isinstance(statement, cst.AnnAssign) and isinstance(statement.target, cst.Name):
        return [(statement.target.value, statement.target)]
    return []


def _value(statement: cst.BaseSmallStatement) -> cst.BaseExpression | None:
    if isinstance(statement, cst.Assign | cst.AnnAssign):
        return statement.value
    return None


def _is_symbol_of(node: cst.BaseExpression, imports: Imports) -> bool:
    """The SDK's `connectivity.symbol_of`: imported by name, or reached
    through a `connectivity` module bound from the SDK."""
    if isinstance(node, cst.Name):
        return imports.names.get(node.value) == SYMBOL_OF
    parts = (dotted(node) or "").split(".")
    if parts[-2:] != ["connectivity", SYMBOL_OF]:
        return False
    return parts[0] in imports.modules or parts[0] in imports.names


class _Found(cst.CSTVisitor):
    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self, imports: Imports) -> None:
        self.imports = imports
        self.found: set[tuple[str, int]] = set()

    def _at(self, rule: str, node: cst.CSTNode) -> None:
        self.found.add((rule, self.get_metadata(PositionProvider, node).start.line))

    def visit_Call(self, node: cst.Call) -> None:
        keywords = {arg.keyword.value: arg for arg in node.args if arg.keyword is not None}
        venues = keywords.get(VENUES)
        if venues is not None and ASSET_CLASSES not in keywords and not _empty(venues.value):
            self._at(CLASSES, venues)
        if HOOK in keywords:
            self._at(SPELLED, keywords[HOOK])
        if _is_symbol_of(node.func, self.imports):
            positional = [arg for arg in node.args if arg.keyword is None]
            if (
                len(positional) < 3
                and "at_ns" not in keywords
                and not any(arg.star for arg in node.args)
            ):
                self._at(TIMED, node)

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        if not isinstance(node.body, cst.IndentedBlock):
            return
        venues: list[cst.CSTNode] = []
        classes = False
        for statement in node.body.body:
            if isinstance(statement, cst.FunctionDef) and statement.name.value == HOOK:
                self._at(SPELLED, statement.name)
            if not isinstance(statement, cst.SimpleStatementLine):
                continue
            for small in statement.body:
                value = _value(small)
                for name, target in _assigned(small):
                    if name == VENUES and not (value is not None and _empty(value)):
                        venues.append(target)
                    elif name == ASSET_CLASSES:
                        classes = True
                    elif name == HOOK:
                        self._at(SPELLED, target)
        if not classes:
            for target in venues:
                self._at(CLASSES, target)

    def visit_AssignTarget(self, node: cst.AssignTarget) -> None:
        if isinstance(node.target, cst.Attribute) and node.target.attr.value == HOOK:
            self._at(SPELLED, node.target)


def rewrite(path: str, text: str) -> Rewritten:
    return Rewritten(text)


def left(path: str, text: str) -> list[Finding]:
    if not path.endswith(".py"):
        return []
    if VENUES not in text and HOOK not in text and SYMBOL_OF not in text:
        return []
    try:
        module = cst.parse_module(text)
    except cst.ParserSyntaxError:
        return []
    found = _Found(imports_of(module))
    MetadataWrapper(module).visit(found)
    return [
        Finding(rule, path, line, line_of(text, line))
        for rule, line in sorted(found.found, key=lambda each: (each[1], each[0]))
    ]
