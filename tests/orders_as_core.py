"""An account's orders in memory, their state and quantities derived as core
derives them: each function is named as core's in `crates/bor/src/orders.rs`
(`Ledger`), read at core 1171ec9f, and does what it does for an order of one
account, for a quantity, with no children, no trigger and venue fills alone.
The SDK's bundle carries no vectors of these figures, so nothing else holds
this copy to core: change it only with core's text beside it."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops

NONE = Decimal(0)
UNKNOWN = ops.PLACEMENT_CONDITION_OUTCOME_UNKNOWN
SUSPENDED = ops.PLACEMENT_CONDITION_SUSPENDED
PENDING = ops.CHANGE_REQUEST_OUTCOME_PENDING
APPLIED = ops.CHANGE_REQUEST_OUTCOME_APPLIED
REFUSED = ops.CHANGE_REQUEST_OUTCOME_REJECTED
ENDS = {
    ops.PLACEMENT_EVENT_CANCELLED: ops.PLACEMENT_STATE_CANCELLED,
    ops.PLACEMENT_EVENT_EXPIRED: ops.PLACEMENT_STATE_EXPIRED,
    ops.PLACEMENT_EVENT_REJECTED: ops.PLACEMENT_STATE_REJECTED,
}


def placement_state_live(state: int) -> bool:
    """`placement_state_live`: the open states."""
    return state in (
        ops.PLACEMENT_STATE_QUEUED,
        ops.PLACEMENT_STATE_SENT,
        ops.PLACEMENT_STATE_WORKING,
        ops.PLACEMENT_STATE_DONE_FOR_DAY,
    )


class Ledger:
    """What the book holds. A placement's record shows its derived state, as
    `placement_record` does; the state as reported (`PlacementHeld.state`) is
    kept apart, in `held_state`."""

    orders: list[ops.Order]
    executions: list[ops.Execution]
    held_state: dict[str, int]

    def of(self, pid: str) -> ops.Placement:
        return next(p for o in self.orders for p in o.placements if p.placement_id == pid)

    def placement_opened(self, order: ops.Order, placement: ops.Placement) -> ops.Placement:
        """`Act::PlacementOpened`, after `order_decide.rs`, `create_placement`:
        a positive quantity on an order released or working. Core compares it
        with nothing the order has left."""
        assert self.state(order) in (ops.ORDER_STATE_RELEASED, ops.ORDER_STATE_WORKING)
        assert as_decimal(placement.quantity) > 0
        self.held_state[placement.placement_id] = placement.status.state
        order.placements.append(placement)
        return order.placements[-1]

    # ── The fold ──

    def _standing(self) -> Iterable[ops.Execution]:
        """Each execution not superseded: a bust stands at nothing."""
        gone = {e.supersedes for e in self.executions if e.supersedes}
        return (e for e in self.executions if e.execution_id not in gone)

    def placement_filled(self, pid: str) -> Decimal:
        """`placement_filled`."""
        mine = (as_decimal(e.quantity) for e in self._standing() if e.placement_id == pid)
        return sum(mine, NONE)

    def placement_state(self, pid: str) -> int:
        """`placement_state`: as reported, filled once its fills reach its
        quantity."""
        held, quantity = self.held_state[pid], as_decimal(self.of(pid).quantity)
        if placement_state_live(held) and quantity and self.placement_filled(pid) >= quantity:
            return ops.PLACEMENT_STATE_FILLED
        return held

    def placement_live(self, pid: str) -> bool:
        """`placement_live`: an open state, or its outcome unknown."""
        state = self.placement_state(pid)
        return placement_state_live(state) or (
            self.condition(pid, UNKNOWN) and state != ops.PLACEMENT_STATE_FILLED
        )

    def placement_open(self, pid: str) -> Decimal:
        """`placement_open`: a live placement's quantity less its fills."""
        if not self.placement_live(pid):
            return NONE
        return max(NONE, as_decimal(self.of(pid).quantity) - self.placement_filled(pid))

    def filled(self, order: ops.Order) -> Decimal:
        """`filled`, the reported sum."""
        return sum((self.placement_filled(p.placement_id) for p in order.placements), NONE)

    def committed(self, order: ops.Order) -> Decimal:
        """`committed`: open at live placements."""
        return sum((self.placement_open(p.placement_id) for p in order.placements), NONE)

    def state(self, order: ops.Order) -> int:
        """`state`, of an order released and not ended."""
        if (filled := self.filled(order)) >= as_decimal(order.quantity):
            return ops.ORDER_STATE_FILLED
        if filled or self.committed(order):
            return ops.ORDER_STATE_WORKING
        return ops.ORDER_STATE_RELEASED

    def idle(self, order: ops.Order) -> Decimal:
        """`quantities`, its `idle`: what is free to place."""
        return as_decimal(order.quantity) - self.filled(order) - self.committed(order)

    # ── What the venue did (`Ledger::reported`) ──

    def pending_changes(self, pid: str) -> list[ops.ChangeRequest]:
        return [c for c in self.of(pid).change_requests if c.outcome == PENDING]

    def condition(self, pid: str, kind: int) -> bool:
        return any(c.condition == kind for c in self.of(pid).status.conditions)

    def _drop(self, held: ops.Placement, *kinds: int) -> None:
        kept = [c for c in held.status.conditions if c.condition not in kinds]
        del held.status.conditions[:]
        held.status.conditions.extend(kept)

    def _stand(self, report: ops.ReportPlacementRequest, kind: int) -> None:
        held = self.of(report.placement_id)
        self._drop(held, kind)
        held.status.conditions.add(
            condition=kind,  # type: ignore[arg-type]
            unknown_reason=report.unknown_reason,
            status_as_reported=report.status_as_reported,
        )

    def refuses_a_change(self, report: ops.ReportPlacementRequest) -> bool:
        """The `Rejected` arm's question: whether a rejection is the venue
        refusing the change last asked for, and not the placement."""
        return (
            report.event == ops.PLACEMENT_EVENT_REJECTED
            and self.held_state[report.placement_id]
            in (ops.PLACEMENT_STATE_WORKING, ops.PLACEMENT_STATE_DONE_FOR_DAY)
            and bool(self.pending_changes(report.placement_id))
        )

    def reported(self, report: ops.ReportPlacementRequest) -> ops.Placement:
        """`reported`: never refused, an ended placement left ended."""
        pid, event = report.placement_id, report.event
        held, state, pending = self.of(pid), self.held_state[pid], self.pending_changes(pid)
        live, now = placement_state_live(state), state
        if report.venue_order_id:
            held.venue_order_id = report.venue_order_id
            if report.venue_order_id not in held.venue_order_ids:
                held.venue_order_ids.append(report.venue_order_id)
        if event in (ops.PLACEMENT_EVENT_REPLACED, ops.PLACEMENT_EVENT_RESTATED):
            if report.HasField("quantity"):
                held.quantity.CopyFrom(report.quantity)
            if report.HasField("limit_price"):
                held.limit_price.CopyFrom(report.limit_price)
        if event == ops.PLACEMENT_EVENT_SENT:
            if state == ops.PLACEMENT_STATE_QUEUED:
                now = ops.PLACEMENT_STATE_SENT
        elif event == ops.PLACEMENT_EVENT_ACKNOWLEDGED:
            if state in (ops.PLACEMENT_STATE_QUEUED, ops.PLACEMENT_STATE_SENT):
                now = ops.PLACEMENT_STATE_WORKING
        elif event == ops.PLACEMENT_EVENT_REPLACED:
            for each in pending:
                if each.placement_change.kind == ops.PLACEMENT_CHANGE_KIND_REPLACE:
                    each.outcome = APPLIED
        elif event == ops.PLACEMENT_EVENT_DONE_FOR_DAY:
            now = ops.PLACEMENT_STATE_DONE_FOR_DAY if live else state
        elif event == ops.PLACEMENT_EVENT_RESTATED:
            if state == ops.PLACEMENT_STATE_DONE_FOR_DAY:
                now = ops.PLACEMENT_STATE_WORKING
        elif event == ops.PLACEMENT_EVENT_SUSPENDED:
            self._stand(report, SUSPENDED)
        elif event == ops.PLACEMENT_EVENT_TRIGGERED:
            self._drop(held, SUSPENDED, ops.PLACEMENT_CONDITION_AWAITING_TRIGGER)
        elif event == ops.PLACEMENT_EVENT_OUTCOME_UNKNOWN:
            self._stand(report, UNKNOWN)
        elif event == ops.PLACEMENT_EVENT_OUTCOME_RESOLVED:
            self._drop(held, UNKNOWN)
        elif self.refuses_a_change(report):
            pending[-1].outcome = REFUSED
        elif event in ENDS:
            now = ENDS[event] if live else state
            if event != ops.PLACEMENT_EVENT_REJECTED:
                self._drop(held, UNKNOWN)
            cancelled = event == ops.PLACEMENT_EVENT_CANCELLED
            for each in pending:
                asked = each.placement_change.kind == ops.PLACEMENT_CHANGE_KIND_CANCEL
                each.outcome = APPLIED if cancelled and asked else REFUSED
        self.held_state[pid] = now
        return self.shown(pid)

    def shown(self, pid: str) -> ops.Placement:
        """`placement_record`: with the state its fills give it."""
        held = self.of(pid)
        held.status.state = self.placement_state(pid)  # type: ignore[assignment]
        return held
