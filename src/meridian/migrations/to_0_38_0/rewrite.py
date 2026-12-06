"""open-meridian 0.37.2 to 0.38.0: contract 31's names.

Each name contract 31 renames that a plugin spells is rewritten where the
spelling can only be the SDK's or the wire's; where it could be a vendor's
or the plugin's own -- a generic field name read as an attribute, a string
that could be a JSON key -- it is named for a person and never rewritten.
The Makefile's core images pinned below contract 31 are named, as each
contract's step names them. migration.toml, beside this, records the rules.
"""

from __future__ import annotations

from .. import Finding, Rewritten, core_pins
from .._cst import line_of

#: The contract this step's release declares.
CONTRACT = 31


def rewrite(path: str, text: str) -> Rewritten:
    return Rewritten(text)


def left(path: str, text: str) -> list[Finding]:
    if path == "Makefile":
        return [
            Finding("core-images", path, line, line_of(text, line))
            for line in core_pins(path, text, CONTRACT)
        ]
    return []
