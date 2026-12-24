"""open-meridian 0.40.0 to 0.40.1: breaking for a connectivity adapter that
replaces orders, with no contract change.

Nothing is rewritten. What a quantity on a venue's replace counts is the
venue's, so an adapter that does not declare it is named by hand:

- `replace-quantity`: a class with the `Trader`'s `replace` and
  `not_replaceable` (`connectivity.Venue`) that sets no `replace_quantity`,
  in its body or on `self`. A test's stand-in is named too: the `Trader`
  asks the same of it.

migration.toml, beside this, records the rule.
"""

from __future__ import annotations

import libcst as cst
from libcst.metadata import MetadataWrapper, PositionProvider

from .. import Finding, Rewritten
from .._cst import line_of

RULE = "replace-quantity"
DECLARED = "replace_quantity"


class _Declares(cst.CSTVisitor):
    """Whether a class sets `replace_quantity`: in its body, as a property,
    or on `self`."""

    def __init__(self) -> None:
        self.found = False

    def _target(self, node: cst.BaseExpression) -> None:
        if isinstance(node, cst.Attribute):
            node = node.attr
        self.found |= isinstance(node, cst.Name) and node.value == DECLARED

    def visit_AssignTarget(self, node: cst.AssignTarget) -> None:
        self._target(node.target)

    def visit_AnnAssign(self, node: cst.AnnAssign) -> None:
        if node.value is not None:
            self._target(node.target)

    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        self.found |= node.name.value == DECLARED


class _Found(cst.CSTVisitor):
    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self) -> None:
        self.lines: list[int] = []

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        methods = {
            each.name.value: each
            for each in node.body.body
            if isinstance(each, cst.FunctionDef)
        }
        if not {"replace", "not_replaceable"} <= methods.keys():
            return
        declares = _Declares()
        node.visit(declares)
        if not declares.found:
            at = self.get_metadata(PositionProvider, methods["replace"].name)
            self.lines.append(at.start.line)


def rewrite(path: str, text: str) -> Rewritten:
    return Rewritten(text)


def left(path: str, text: str) -> list[Finding]:
    if not path.endswith(".py") or "not_replaceable" not in text:
        return []
    try:
        module = cst.parse_module(text)
    except cst.ParserSyntaxError:
        return []
    found = _Found()
    MetadataWrapper(module).visit(found)
    return [Finding(RULE, path, line, line_of(text, line)) for line in found.lines]
