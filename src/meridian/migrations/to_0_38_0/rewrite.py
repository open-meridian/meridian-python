"""open-meridian 0.37.2 to 0.38.0: contract 31's names.

Each name contract 31 renames that a plugin spells is rewritten where the
spelling can only be the SDK's or the wire's; where it could be a vendor's
or the plugin's own -- a generic field name read as an attribute, a string
that could be a JSON key -- it is named for a person and never rewritten.
The request fields contract 31 removes (deprecated since contract v11, read
by no sidecar of 31) are dropped where a keyword of the SDK's spells one,
and named for a person where the keyword said something. The Makefile's
core images pinned below contract 31 are named, as each contract's step
names them. migration.toml, beside this, records the rules.
"""

from __future__ import annotations

from collections.abc import Sequence

import libcst as cst
from libcst.metadata import MetadataWrapper, PositionProvider

from .. import Finding, Rewritten, core_pins
from .._cst import Imports, dotted, imports_of, line_of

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
    # N5: ListAccounts replaces both (rows 34 and 35).
    "ReadAccountsForLinking": ("ListAccounts", "list-accounts-rows"),
    "ReadAccountsForPlacement": ("ListAccounts", "list-accounts-rows"),
}  # fmt: skip

#: meridian.plugin.v1.Delivery's arms, renamed with their events (rows 28
#: to 33): as an attribute of a Delivery the step can see (`_delivery`), a
#: keyword of the SDK's Delivery, and a string only where the wire's oneof
#: is meant -- HasField's or ClearField's argument, or compared with or
#: matched on a WhichOneof. Elsewhere the name could be the plugin's own or
#: a vendor's -- a method of its own, a row's field -- and is named for a
#: person (0.38.1), except as a call's method, which no arm is.
ARMS = {
    f"{record}_updated": f"{record}_changed"
    for record in (
        "order", "placement", "booking", "locate", "custodial_position", "derived_series",
    )
}  # fmt: skip

#: The role classes' handlers, following their arms (rows 43 to 48): a
#: method so named in a class deriving from the SDK's (a role class, or a
#: class of the file deriving from one), and an attribute so named of self,
#: cls or super() in one. A plugin's class overriding the old name would
#: never be called. A class of the plugin's own keeps its methods (0.38.1):
#: one of no base, unsaid; one whose base the step cannot see, and an
#: attribute of another object, named for a person.
HANDLERS = {f"on_{old}": f"on_{new}" for old, new in ARMS.items()}

#: Methods renamed wherever a class defines one or an attribute names one,
#: each with its rule: the custody role's typed op, and a test's stand-in
#: for it (row 36).
_METHODS = {"read_accounts_for_linking": ("list_accounts", "list-accounts-op")}

#: Names renamed wherever a name spells them, each with its rule: none is
#: a word a plugin or a vendor would use for anything else.
_NAMES = {
    **{old: (new, "changed-event-classes") for old, new in CLASSES.items()},
    **{old: (new, "bounds-counts") for old, new in BOUNDS.items()},
    "ReadAccountsForLinkingParams": ("ListAccountsParams", "list-accounts-classes"),
    "ReadAccountsForLinkingResult": ("ListAccountsResult", "list-accounts-classes"),
}

#: The account reads' old rows, which become one: a list, tuple or set the
#: rewrite left naming ListAccounts twice keeps the first.
_ACCOUNT_ROWS = ("ReadAccountsForLinking", "ReadAccountsForPlacement")

_CURRENCIES = {
    "dealt_currency": "dealt_currency_instrument_id",
    "quote_currency": "quote_currency_instrument_id",
}
_PAIR = {"pair": "pair_instrument_ids"}
_DESTINATION = {"destination": "destination_venue_id"}
#: A leg's fill names its package's fill by the venue's ID (contract 31,
#: row 43): the typed op's keyword, which a book of 31 no longer accepts.
#: A recorded Execution's package_execution_id is the book's own and is
#: read as before, so no attribute, string or class keyword is named.
_LEG = {"package_execution_id": "package_venue_execution_id"}

#: The fields a record's ID names (rows 1 to 15), by the SDK's class whose
#: keyword spells one -- the wire's message, its plugin.v1 mirror, a typed
#: op's Params, and the SDK's own value class of the name. Only these
#: keywords are rewritten: a plugin's own record keeps a field so named,
#: as its stored rows do, so an attribute read or a string is a person's.
FIELDS = {
    "Order": _CURRENCIES,
    "ProposeOrderRequest": _CURRENCIES,
    "ProposeOrderParams": _CURRENCIES,
    "Job": {"reporting_currency": "reporting_currency_instrument_id"},
    "ReportValueDateRollRequest": _PAIR,
    "ReportValueDateRollParams": _PAIR,
    "SpotDateRule": _PAIR,
    "SpotDateInputs": _PAIR,
    "TenorDateInputs": _PAIR,
    "Placement": _DESTINATION,
    "CreatePlacementRequest": _DESTINATION,
    "CreatePlacementParams": _DESTINATION,
    "Bond": {"stripped_from": "stripped_from_instrument_id"},
    "SourceChoice": {"named": "named_datasets"},
    "Alert": {"due_by": "due_by_ns"},
    "EntryMeta": {"event_time_ns": "published_at_ns"},
}

#: The typed ops whose keywords follow their Params' fields, on any
#: receiver, unless the plugin defines a method of the name taking the old
#: keyword itself (`given`).
OPS = {
    "propose_order": _CURRENCIES,
    "create_placement": _DESTINATION,
    "report_value_date_roll": _PAIR,
    "report_execution": _LEG,
}

#: The rule an op's renamed keyword is counted under, where it is not
#: field-keywords.
_OP_RULES = {"report_execution": "leg-package-fill"}

#: Every old field name, and its new one.
OLD_FIELDS = {old: new for renamed in FIELDS.values() for old, new in renamed.items()}

#: The request fields contract 31 removes (C7), by the class whose keyword
#: spells one -- the SDK's own or the wire's, and a typed op's Params --
#: and the rule that drops it.
_COUNTED = {"also_counted_in_cash": "counted-in-cash-removed"}
_ASSUMED = {"currency_assumed": "currency-assumed-removed"}
REMOVED = {
    "ExternalAccount": {"venue_account_type": "venue-account-type-removed"},
    "RecordHoldingParams": {**_ASSUMED, **_COUNTED},
    "RecordHoldingsStatementParams": _ASSUMED,
}

#: The typed ops taking a removed field as a keyword, on any receiver,
#: unless the plugin defines a method of the name taking it itself (`given`).
REMOVED_OPS = {
    "record_holding": {**_ASSUMED, **_COUNTED},
    "record_holdings_statement": _ASSUMED,
}

#: What a removed keyword says nothing with: its default.
_UNSAID = ("False", "None", '""', "''")

#: The old names no plugin's own proto would spell, renamed as HasField's
#: or ClearField's argument; `pair`, `named` and `destination` are not.
_HAS_FIELD = {
    old: new for old, new in OLD_FIELDS.items() if old not in ("pair", "named", "destination")
}

#: (op, old keyword) pairs a method of the plugin's own takes: its calls
#: keep the keyword, and are named for a person.
_own: set[tuple[str, str]] = set()


class _Defs(cst.CSTVisitor):
    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        renamed = OPS.get(node.name.value) or REMOVED_OPS.get(node.name.value)
        if renamed is None:
            return
        params = node.params
        for param in (*params.posonly_params, *params.params, *params.kwonly_params):
            if param.name.value in renamed:
                _own.add((node.name.value, param.name.value))


def given(files: dict[str, str]) -> None:
    """The plugin's own methods of a typed op's name, read whole first."""
    _own.clear()
    for path, text in sorted(files.items()):
        if not path.endswith(".py") or not any(
            f"def {op}" in text for op in (*OPS, *REMOVED_OPS)
        ):
            continue
        try:
            module = cst.parse_module(text)
        except cst.ParserSyntaxError:
            continue
        module.visit(_Defs())


def _value(node: cst.SimpleString) -> str | None:
    value = node.evaluated_value
    return value if isinstance(value, str) else None


def _string(node: cst.SimpleString, value: str) -> cst.SimpleString:
    """`node` holding `value` instead, in its own prefix and quotes: every
    value written is a name, with nothing to escape."""
    return node.with_changes(value=f"{node.prefix}{node.quote}{value}{node.quote}")


def sdk_callee(func: cst.BaseExpression, imports: Imports) -> str | None:
    """The name a call's callee has in the SDK, when the SDK binds it: a
    name imported from a meridian module, or an attribute of one so bound
    (`ops.Order` for `from meridian.plugin.v1 import operations_pb2 as ops`,
    `meridian.Job`). None for anything else, a plugin's own class of the
    same name among them."""
    if isinstance(func, cst.Name):
        return imports.names.get(func.value)
    if isinstance(func, cst.Attribute):
        base = dotted(func.value)
        root = None if base is None else base.split(".")[0]
        if root is not None and (root in imports.modules or root in imports.names):
            return func.attr.value
    return None


def removed_in(call: cst.Call, imports: Imports) -> tuple[dict[str, str], str | None] | None:
    """The removed fields a call's keywords may spell, and the typed op it
    is (None for a class), or None where its callee takes none of them."""
    removed = REMOVED.get(sdk_callee(call.func, imports) or "")
    if removed is not None:
        return removed, None
    if isinstance(call.func, cst.Attribute):
        op = call.func.attr.value
        if op in REMOVED_OPS:
            return REMOVED_OPS[op], op
    return None


def _removed_rule(arg: cst.Arg, removed: dict[str, str], op: str | None) -> str | None:
    """The rule dropping `arg`, or None where it is no removed field's
    keyword, or a method of the plugin's own takes it."""
    name = None if arg.keyword is None else arg.keyword.value
    if name is None or name not in removed or (op, name) in _own:
        return None
    return removed[name]


def _method(node: cst.BaseExpression, *names: str) -> bool:
    """A call of a method named one of `names`: `x.WhichOneof(...)`."""
    return (
        isinstance(node, cst.Call)
        and isinstance(node.func, cst.Attribute)
        and node.func.attr.value in names
    )


def _once(
    original: cst.List | cst.Tuple | cst.Set, updated: cst.List | cst.Tuple | cst.Set
) -> list[cst.BaseElement]:
    """`updated`'s elements, with one "ListAccounts" of those this step made
    from the account reads -- none where the plugin named it already -- and
    every one the plugin wrote itself."""

    def listed(element: cst.BaseElement) -> bool:
        return isinstance(element.value, cst.SimpleString) and (
            _value(element.value) == "ListAccounts"
        )

    pairs = list(zip(original.elements, updated.elements, strict=True))
    made = [
        isinstance(before.value, cst.SimpleString) and _value(before.value) in _ACCOUNT_ROWS
        for before, _ in pairs
    ]
    held = any(listed(after) and not mine for (_, after), mine in zip(pairs, made, strict=True))
    kept: list[cst.BaseElement] = []
    for (_, after), mine in zip(pairs, made, strict=True):
        if mine and listed(after):
            if held:
                if after is updated.elements[-1] and kept:
                    kept[-1] = kept[-1].with_changes(comma=after.comma)
                continue
            held = True
        kept.append(after)
    return kept


class _Names(cst.CSTTransformer):
    def __init__(self, imports: Imports) -> None:
        super().__init__()
        self.imports = imports
        self.rules: list[str] = []
        self.classes = 0
        # The scopes the rewrite is in, innermost last: a class, whether it
        # derives from the SDK's; a function, or the module, the names it
        # binds to the SDK's Delivery.
        self.scopes: list[bool | set[str]] = [set()]
        # The file's classes deriving from the SDK's, so far.
        self.roles: set[str] = set()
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

    def _arm(self, node: cst.BaseExpression) -> cst.BaseExpression:
        """A string naming an arm, renamed; a tuple, list or set of them,
        each; anything else as it is."""
        if isinstance(node, cst.SimpleString):
            new = ARMS.get(_value(node) or "")
            if new is None:
                return node
            self.rules.append("delivery-arms")
            return _string(node, new)
        if isinstance(node, cst.Tuple | cst.List | cst.Set):
            return node.with_changes(
                elements=[
                    each.with_changes(value=self._arm(each.value)) for each in node.elements
                ]
            )
        return node

    def leave_List(self, original_node: cst.List, updated_node: cst.List) -> cst.List:
        return updated_node.with_changes(elements=_once(original_node, updated_node))

    def leave_Tuple(self, original_node: cst.Tuple, updated_node: cst.Tuple) -> cst.Tuple:
        elements = _once(original_node, updated_node)
        if len(elements) == 1 and not isinstance(elements[0].comma, cst.Comma):
            elements = [elements[0].with_changes(comma=cst.Comma())]
        return updated_node.with_changes(elements=elements)

    def leave_Set(self, original_node: cst.Set, updated_node: cst.Set) -> cst.Set:
        return updated_node.with_changes(elements=_once(original_node, updated_node))

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        self.classes += 1
        role = any(
            sdk_callee(base.value, self.imports) is not None
            or (isinstance(base.value, cst.Name) and base.value.value in self.roles)
            for base in node.bases
        )
        if role:
            self.roles.add(node.name.value)
        self.scopes.append(role)

    def leave_ClassDef(
        self, original_node: cst.ClassDef, updated_node: cst.ClassDef
    ) -> cst.ClassDef:
        self.classes -= 1
        self.scopes.pop()
        return updated_node

    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        params = node.params
        self.scopes.append(
            {
                param.name.value
                for param in (*params.posonly_params, *params.params, *params.kwonly_params)
                if param.annotation is not None
                and self._is_delivery(param.annotation.annotation)
            }
        )

    def leave_FunctionDef(
        self, original_node: cst.FunctionDef, updated_node: cst.FunctionDef
    ) -> cst.FunctionDef:
        self.scopes.pop()
        name = updated_node.name.value
        if name in HANDLERS and self.scopes[-1] is True:
            renamed: tuple[str, str] | None = (HANDLERS[name], "changed-handlers")
        else:
            renamed = _METHODS.get(name) if self.classes else None
        if renamed is None:
            return updated_node
        new, rule = renamed
        self.rules.append(rule)
        return updated_node.with_changes(name=updated_node.name.with_changes(value=new))

    def _is_delivery(self, node: cst.BaseExpression) -> bool:
        """`node` names the SDK's Delivery: `ops.Delivery`, `Delivery`."""
        return sdk_callee(node, self.imports) == "Delivery"

    def _bind(self, target: cst.BaseExpression) -> None:
        """`target`, a name, bound to the SDK's Delivery in this scope."""
        bound = next(each for each in reversed(self.scopes) if isinstance(each, set))
        if isinstance(target, cst.Name):
            bound.add(target.value)

    def visit_Assign(self, node: cst.Assign) -> None:
        if isinstance(node.value, cst.Call) and self._is_delivery(node.value.func):
            for target in node.targets:
                self._bind(target.target)

    def visit_AnnAssign(self, node: cst.AnnAssign) -> None:
        if self._is_delivery(node.annotation.annotation) or (
            isinstance(node.value, cst.Call) and self._is_delivery(node.value.func)
        ):
            self._bind(node.target)

    def _delivery(self, node: cst.BaseExpression) -> bool:
        """`node` is a Delivery the step can see: a name a parameter's
        annotation or an assignment binds to the SDK's, `heard.message`, or
        a Delivery made there."""
        if isinstance(node, cst.Name):
            return any(isinstance(each, set) and node.value in each for each in self.scopes)
        if isinstance(node, cst.Call):
            return self._is_delivery(node.func)
        return dotted(node) == "heard.message"

    def _role_self(self, node: cst.BaseExpression) -> bool:
        """`node` is self, cls or super() in a class deriving from the
        SDK's: a role class's handler, overridden or inherited."""
        within = next((each for each in reversed(self.scopes) if isinstance(each, bool)), False)
        return within and (
            (isinstance(node, cst.Name) and node.value in ("self", "cls"))
            or (
                isinstance(node, cst.Call)
                and isinstance(node.func, cst.Name)
                and node.func.value == "super"
            )
        )

    def leave_Attribute(
        self, original_node: cst.Attribute, updated_node: cst.Attribute
    ) -> cst.Attribute:
        attr = updated_node.attr.value
        if attr in HANDLERS and self._role_self(updated_node.value):
            renamed: tuple[str, str] | None = (HANDLERS[attr], "changed-handlers")
        elif attr in ARMS and self._delivery(updated_node.value):
            renamed = (ARMS[attr], "delivery-arms")
        else:
            renamed = _METHODS.get(attr)
        if renamed is None:
            return updated_node
        new, rule = renamed
        self.rules.append(rule)
        return updated_node.with_changes(attr=updated_node.attr.with_changes(value=new))

    def leave_Call(self, original_node: cst.Call, updated_node: cst.Call) -> cst.Call:
        if _method(updated_node, "HasField", "ClearField") and updated_node.args:
            first = updated_node.args[0]
            return updated_node.with_changes(
                args=[
                    first.with_changes(value=self._field(first.value)),
                    *updated_node.args[1:],
                ]
            )
        removing = removed_in(updated_node, self.imports)
        if removing is not None:
            return self._dropped(updated_node, *removing)
        callee = sdk_callee(updated_node.func, self.imports)
        if callee == "Delivery":
            return updated_node.with_changes(args=[self._keyword(a) for a in updated_node.args])
        renamed = FIELDS.get(callee or "")
        op = None
        if renamed is None and isinstance(updated_node.func, cst.Attribute):
            op = updated_node.func.attr.value
            renamed = OPS.get(op)
        if renamed is None:
            return updated_node
        return updated_node.with_changes(
            args=[self._field_keyword(a, renamed, op) for a in updated_node.args]
        )

    def _dropped(self, call: cst.Call, removed: dict[str, str], op: str | None) -> cst.Call:
        """`call` without the removed fields' keywords, the last kept taking
        the last argument's comma."""
        kept: list[cst.Arg] = []
        for arg in call.args:
            rule = _removed_rule(arg, removed, op)
            if rule is None:
                kept.append(arg)
            else:
                self.rules.append(rule)
        if len(kept) == len(call.args):
            return call
        if kept and kept[-1] is not call.args[-1]:
            kept[-1] = kept[-1].with_changes(comma=call.args[-1].comma)
        return call.with_changes(args=kept)

    def _field(self, node: cst.BaseExpression) -> cst.BaseExpression:
        """HasField's or ClearField's argument: an arm, or a distinctive
        field's old name, renamed."""
        if isinstance(node, cst.SimpleString):
            new = _HAS_FIELD.get(_value(node) or "")
            if new is not None:
                self.rules.append("field-has-field")
                return _string(node, new)
        return self._arm(node)

    def _field_keyword(self, arg: cst.Arg, renamed: dict[str, str], op: str | None) -> cst.Arg:
        old = None if arg.keyword is None else arg.keyword.value
        new = None if old is None else renamed.get(old)
        if new is None or arg.keyword is None or (op, old) in _own:
            return arg
        self.rules.append(_OP_RULES.get(op or "", "field-keywords"))
        return arg.with_changes(keyword=arg.keyword.with_changes(value=new))

    def _keyword(self, arg: cst.Arg) -> cst.Arg:
        new = None if arg.keyword is None else ARMS.get(arg.keyword.value)
        if new is None or arg.keyword is None:
            return arg
        self.rules.append("delivery-arms")
        return arg.with_changes(keyword=arg.keyword.with_changes(value=new))

    def leave_Comparison(
        self, original_node: cst.Comparison, updated_node: cst.Comparison
    ) -> cst.Comparison:
        operands: Sequence[cst.BaseExpression] = [
            updated_node.left,
            *(target.comparator for target in updated_node.comparisons),
        ]
        if not any(_method(each, "WhichOneof") for each in operands):
            return updated_node
        return updated_node.with_changes(
            left=self._arm(updated_node.left),
            comparisons=[
                target.with_changes(comparator=self._arm(target.comparator))
                for target in updated_node.comparisons
            ],
        )

    def leave_Match(self, original_node: cst.Match, updated_node: cst.Match) -> cst.Match:
        if not _method(updated_node.subject, "WhichOneof"):
            return updated_node
        return updated_node.with_changes(
            cases=[
                case.with_changes(pattern=self._pattern(case.pattern))
                for case in updated_node.cases
            ]
        )

    def _pattern(self, pattern: cst.MatchPattern) -> cst.MatchPattern:
        if isinstance(pattern, cst.MatchValue):
            return pattern.with_changes(value=self._arm(pattern.value))
        if isinstance(pattern, cst.MatchOr):
            return pattern.with_changes(
                patterns=[
                    each.with_changes(pattern=self._pattern(each.pattern))
                    for each in pattern.patterns
                ]
            )
        if isinstance(pattern, cst.MatchAs) and pattern.pattern is not None:
            return pattern.with_changes(pattern=self._pattern(pattern.pattern))
        return pattern

    def leave_Name(self, original_node: cst.Name, updated_node: cst.Name) -> cst.Name:
        renamed = _NAMES.get(updated_node.value)
        if renamed is None:
            return updated_node
        new, rule = renamed
        self.rules.append(rule)
        return updated_node.with_changes(value=new)


#: Every removed field's name.
_REMOVED_NAMES = tuple({name for removed in REMOVED.values() for name in removed})


def _mentions(text: str) -> bool:
    """Whether the file spells any name this step rewrites: most do not,
    and are not parsed."""
    return any(
        old in text
        for old in (*_NAMES, *ROWS, *ARMS, *_METHODS, *OLD_FIELDS, *_REMOVED_NAMES, *_LEG)
    )


class _Said(cst.CSTVisitor):
    """A removed field's keyword the rewrite drops that said something --
    True, the venue's type, anything but its default -- by its line."""

    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self, imports: Imports) -> None:
        super().__init__()
        self.imports = imports
        self.lines: list[int] = []

    def visit_Call(self, node: cst.Call) -> None:
        removing = removed_in(node, self.imports)
        if removing is None:
            return
        for arg in node.args:
            if _removed_rule(arg, *removing) is not None and (
                cst.Module([]).code_for_node(arg.value) not in _UNSAID
            ):
                self.lines.append(self.get_metadata(PositionProvider, arg).start.line)


def rewrite(path: str, text: str) -> Rewritten:
    if not path.endswith(".py") or not _mentions(text):
        return Rewritten(text)
    module = cst.parse_module(text)
    imports = imports_of(module)
    said = _Said(imports)
    if any(name in text for name in _REMOVED_NAMES):
        MetadataWrapper(module).visit(said)
    names = _Names(imports)
    rewritten = module.visit(names)
    findings = tuple(
        Finding("removed-field-said", path, line, line_of(text, line))
        for line in sorted(set(said.lines))
    )
    return Rewritten(rewritten.code, tuple(names.rules), findings)


class _Left(cst.CSTVisitor):
    """What is left by hand in a file the rewrites have run over."""

    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self) -> None:
        super().__init__()
        self.found: set[tuple[int, str]] = set()
        self.parts: set[int] = set()
        self.methods: set[int] = set()
        # The scopes it is in, innermost last: a class, whether it names a
        # base; a function, None.
        self.scopes: list[bool | None] = []

    def _at(self, node: cst.CSTNode, rule: str) -> None:
        self.found.add((self.get_metadata(PositionProvider, node).start.line, rule))

    def visit_Expr(self, node: cst.Expr) -> None:
        if isinstance(node.value, cst.SimpleString):
            self.parts.add(id(node.value))

    def visit_ConcatenatedString(self, node: cst.ConcatenatedString) -> bool:
        return False  # a part of a joined string is no key of its own

    def visit_SimpleString(self, node: cst.SimpleString) -> None:
        if id(node) in self.parts:
            return
        value = _value(node) or ""
        if value in ARMS:
            self._at(node, "arm-key")
        elif value in OLD_FIELDS:
            self._at(node, "field-key")

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        self.scopes.append(
            any(
                not (isinstance(b.value, cst.Name) and b.value.value == "object")
                for b in node.bases
            )
        )

    def leave_ClassDef(self, original_node: cst.ClassDef) -> None:
        self.scopes.pop()

    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        # A handler's old name left defined in a class with a base: the
        # base may be a role class the step could not see. A class of no
        # base is the plugin's own.
        if node.name.value in HANDLERS and self.scopes and self.scopes[-1]:
            self._at(node.name, "arm-key")
        self.scopes.append(None)

    def leave_FunctionDef(self, original_node: cst.FunctionDef) -> None:
        self.scopes.pop()

    def visit_Call(self, node: cst.Call) -> None:
        func = node.func
        if isinstance(func, cst.Attribute):
            # A call's method is no field read: its receiver is visited.
            self.methods.add(id(func))
            renamed = OPS.get(func.attr.value, {})
            if any(a.keyword is not None and a.keyword.value in renamed for a in node.args):
                self._at(node, "field-own-op")
        for arg in node.args:
            if arg.keyword is not None and arg.keyword.value in ARMS:
                self._at(arg, "arm-key")

    def visit_Attribute(self, node: cst.Attribute) -> None:
        # An attribute of self or cls is the plugin's own object's.
        own = isinstance(node.value, cst.Name) and node.value.value in ("self", "cls")
        attr = node.attr.value
        if attr in OLD_FIELDS and id(node) not in self.methods and not own:
            self._at(node.attr, "field-read")
        # An arm or a handler left on another object: a call's method is no
        # arm, but may be a role object's handler.
        if not own and (attr in HANDLERS or (attr in ARMS and id(node) not in self.methods)):
            self._at(node.attr, "arm-key")


def left(path: str, text: str) -> list[Finding]:
    if path == "Makefile":
        return [
            Finding("core-images", path, line, line_of(text, line))
            for line in core_pins(path, text, CONTRACT)
        ]
    if not path.endswith(".py") or not any(old in text for old in (*ARMS, *OLD_FIELDS, *_LEG)):
        return []
    found = _Left()
    MetadataWrapper(cst.parse_module(text)).visit(found)
    return [
        Finding(rule, path, line, line_of(text, line)) for line, rule in sorted(found.found)
    ]
