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

#: Names renamed wherever a name spells them, each with its rule: none is
#: a word a plugin or a vendor would use for anything else.
_NAMES = {
    **{old: (new, "changed-event-classes") for old, new in CLASSES.items()},
    **{old: (new, "bounds-counts") for old, new in BOUNDS.items()},
}


class _Names(cst.CSTTransformer):
    def __init__(self) -> None:
        super().__init__()
        self.rules: list[str] = []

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
    return any(old in text for old in _NAMES)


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
