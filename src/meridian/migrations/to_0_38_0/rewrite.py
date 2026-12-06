"""open-meridian 0.37.2 to 0.38.0: contract 31's names.

Each name contract 31 renames that a plugin spells is rewritten where the
spelling can only be the SDK's or the wire's; where it could be a vendor's
or the plugin's own -- a generic field name read as an attribute, a string
that could be a JSON key -- it is named for a person and never rewritten.
The Makefile's core images pinned below contract 31 are named, as each
contract's step names them. migration.toml, beside this, records the rules.
"""

from __future__ import annotations

import libcst as cst

from .. import Finding, Rewritten, core_pins
from .._cst import line_of

#: The contract this step's release declares.
CONTRACT = 31

#: The events a record's change sends, named for the change (rows 16 to 21
#: of names-31's rules): the wire's classes, wherever a name spells one.
CLASSES = {
    f"{record}UpdatedEvent": f"{record}ChangedEvent"
    for record in (
        "Order", "Placement", "Booking", "Locate", "CustodialPosition", "DerivedSeries",
    )
}  # fmt: skip

#: meridian.bounds' counts, following their fields (rows 49 to 56).
BOUNDS = {
    "DERIVED_SERIES_UPDATED_EVENT_VALUES_COUNT": "DERIVED_SERIES_CHANGED_EVENT_VALUES_COUNT",
    "DERIVED_SERIES_UPDATED_EVENT_FIGURES_COUNT": "DERIVED_SERIES_CHANGED_EVENT_FIGURES_COUNT",
    "DERIVED_SERIES_UPDATED_EVENT_NOT_EVALUATED_COUNT": (
        "DERIVED_SERIES_CHANGED_EVENT_NOT_EVALUATED_COUNT"
    ),
    "REPORT_VALUE_DATE_ROLL_REQUEST_PAIR_COUNT": (
        "REPORT_VALUE_DATE_ROLL_REQUEST_PAIR_INSTRUMENT_IDS_COUNT"
    ),
    "SPOT_DATE_INPUTS_PAIR_COUNT": "SPOT_DATE_INPUTS_PAIR_INSTRUMENT_IDS_COUNT",
    "TENOR_DATE_INPUTS_PAIR_COUNT": "TENOR_DATE_INPUTS_PAIR_INSTRUMENT_IDS_COUNT",
    "SPOT_DATE_RULE_PAIR_COUNT": "SPOT_DATE_RULE_PAIR_INSTRUMENT_IDS_COUNT",
    "SOURCE_CHOICE_NAMED_COUNT": "SOURCE_CHOICE_NAMED_DATASETS_COUNT",
}

#: The rows a record's change is heard by, renamed with their events (rows
#: 22 to 27), and the four rows N2 renamed (rows 39 to 42): a string whose
#: whole value is one, wherever it is -- a row list, a subscription, a
#: delivery's name, a dict's key -- and no other. A row's name is no word a
#: vendor or a plugin's own data uses.
ROWS = {
    **{f"{record}Updated": (f"{record}Changed", "changed-rows") for record in (
        "Order", "Placement", "Booking", "Locate", "CustodialPosition", "DerivedSeries",
    )},
    "ReadMoves": ("ListMoves", "n2-rows"),
    "ListUsageReports": ("ListInstrumentUsageReports", "n2-rows"),
    "SetReportsUsage": ("SetReportsInstrumentUsage", "n2-rows"),
    "WithdrawPermission": ("RevokePermission", "n2-rows"),
}  # fmt: skip

#: Names renamed wherever a name spells them, each with its rule: none is
#: a word a plugin or a vendor would use for anything else.
_NAMES = {
    **{old: (new, "changed-event-classes") for old, new in CLASSES.items()},
    **{old: (new, "bounds-counts") for old, new in BOUNDS.items()},
}


def _value(node: cst.SimpleString) -> str | None:
    value = node.evaluated_value
    return value if isinstance(value, str) else None


def _string(node: cst.SimpleString, value: str) -> cst.SimpleString:
    """`node` holding `value` instead, in its own prefix and quotes: every
    value written is a name, with nothing to escape."""
    return node.with_changes(value=f"{node.prefix}{node.quote}{value}{node.quote}")


class _Names(cst.CSTTransformer):
    def __init__(self) -> None:
        super().__init__()
        self.rules: list[str] = []
        # Strings that are not a value of their own: a docstring, or a part
        # of an implicitly joined string.
        self.parts: set[int] = set()

    def visit_Expr(self, node: cst.Expr) -> None:
        self._part(node.value)

    def visit_ConcatenatedString(self, node: cst.ConcatenatedString) -> None:
        self._part(node.left)
        self._part(node.right)

    def _part(self, node: cst.BaseExpression) -> None:
        if isinstance(node, cst.SimpleString):
            self.parts.add(id(node))
        elif isinstance(node, cst.ConcatenatedString):
            self._part(node.left)
            self._part(node.right)

    def leave_SimpleString(
        self, original_node: cst.SimpleString, updated_node: cst.SimpleString
    ) -> cst.SimpleString:
        if id(original_node) in self.parts:
            return updated_node
        renamed = ROWS.get(_value(updated_node) or "")
        if renamed is None:
            return updated_node
        new, rule = renamed
        self.rules.append(rule)
        return _string(updated_node, new)

    def leave_Name(self, original_node: cst.Name, updated_node: cst.Name) -> cst.Name:
        renamed = _NAMES.get(updated_node.value)
        if renamed is None:
            return updated_node
        new, rule = renamed
        self.rules.append(rule)
        return updated_node.with_changes(value=new)


def _mentions(text: str) -> bool:
    """Whether the file spells any name this step rewrites: most do not,
    and are not parsed."""
    return any(old in text for old in (*_NAMES, *ROWS))


def rewrite(path: str, text: str) -> Rewritten:
    if not path.endswith(".py") or not _mentions(text):
        return Rewritten(text)
    module = cst.parse_module(text)
    names = _Names()
    rewritten = module.visit(names)
    return Rewritten(rewritten.code, tuple(names.rules))


def left(path: str, text: str) -> list[Finding]:
    if path == "Makefile":
        return [
            Finding("core-images", path, line, line_of(text, line))
            for line in core_pins(path, text, CONTRACT)
        ]
    return []
