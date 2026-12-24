"""The book of record the generated `Trader` sequences run against, and the
replaces' tests: its facts, reads and failures as core has them."""

from __future__ import annotations

import json
from collections import Counter
from decimal import Decimal
from typing import Any

from meridian import CommandRefused
from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import connectivity
from meridian.roles.connectivity import (
    Originated,
    Sent,
    testing,
)
from meridian.suites import Recorder
from meridian.v1 import sidecar_pb2
from orders_as_core import (
    ENDS,
    PENDING,
    Ledger,
)
from test_connectivity_trader import Rig
from trader_exchange import Exchange
from trader_failures import FAILURES, STATUS, raised

REPLACE = ops.PLACEMENT_CHANGE_KIND_REPLACE


class Book(Ledger, Rig):
    """The book of record as core keeps it: each fact checked by its key, a
    placement moved by its events (`orders_as_core.py`), a read that may be
    behind, and each call failing as `failing` says next."""

    def __init__(self, recorder: Recorder, exchange: Exchange) -> None:
        super().__init__(recorder, broker=exchange, sent=Sent(None))
        self.exchange = exchange
        self.held_state = {}
        #: The stops' requests recorded.
        self.asked = 0
        self.failing: dict[str, list[str]] = {}
        self.away: dict[str, str] = {}
        self.keys: dict[str, tuple[bytes, Any]] = {}
        self.behind = self.reached = 0
        self.unmapped = False
        self.wrong: list[str] = []
        self.ends: Counter[str] = Counter()
        self.undated = 0
        #: Every call fails with no code, for as long as it lasts.
        self.outage = False
        #: The journal: each placement as last read, and where it changed.
        self.journal = 0
        self.last_read: dict[str, bytes] = {}
        self.changed: dict[str, int] = {}
        #: Whether a read of all is in two pages, and what is done between.
        self.between: Any = None
        #: Of each change refused while the venue had taken back a fill still
        #: held here: the executions held then.
        self.taken_back: dict[str, set[str]] = {}
        #: The change requests given to this process, heard or read; and those
        #: closed by a refusal before it was given them.
        self.given: set[str] = set()
        self.closed_first: set[str] = set()
        self.closed_by_another: set[str] = set()
        #: Those closed as nothing the Trader could send, not by the venue.
        self.unsupported: set[str] = set()
        #: What each placement was refused and has not recorded since.
        self.refused: dict[str, set[str]] = {}
        #: Whether a read leaves out the fills on no placement.
        self.narrows = False
        #: The placements a fact of which was: named, though told since.
        self.named: set[str] = set()
        #: The trading instructions in force, others' before this plugin's.
        self.instructions = [
            ops.TradingInstruction(
                target=ops.TradingInstructionTarget(account_id=f"ACC-other-{n}"),
                value=ops.TRADING_INSTRUCTION_VALUE_STOP,
                entry=ops.EntryMeta(entry_id=f"ENT-other-{n}"),
                last_change=ops.JournalRef(partition="control", sequence=n),
            )
            for n in (1, 2)
        ]
        self.instructed = 2
        for row, works in (
            ("ReportExecution", self._fact),
            ("ReportPlacement", self._event),
            ("RequestPlacementChange", self._requested),
            ("ListOrders", self._read),
            ("ListTradingInstructions", self._in_force),
            ("ComputeDate", self._dated),
        ):
            recorder.answer(
                row, lambda asked, row=row, works=works: self._call(row, works, asked)
            )

    def gives(self, placements: Any) -> None:
        self.given |= {c.change_request_id for p in placements for c in p.change_requests}

    async def hear(self, *placements: ops.Placement) -> None:
        self.gives(placements)
        await super().hear(*placements)

    def make(self) -> Any:
        trader = super().make()
        listed = trader._listed

        async def before_a_replace(*asked: Any) -> Any:
            self.fake.polled = False
            try:
                return await listed(*asked)
            finally:
                self.fake.polled = True

        trader._listed = before_a_replace  # type: ignore[method-assign]
        replaces = trader._replace

        async def by_its_request(*asked: Any) -> None:
            self.exchange.asking = asked[4].change_request_id
            await replaces(*asked)

        trader._replace = by_its_request  # type: ignore[method-assign]
        return trader

    def _call(self, row: str, works: Any, asked: Any) -> Any:
        named = getattr(asked, "placement_id", "") or getattr(asked, "venue_order_id", "")
        if self.outage:
            raise raised(STATUS.ABORTED)
        waiting = self.failing.get(row)
        away = self.away.get(named, "") if row == "ReportExecution" else ""
        how = waiting.pop(0) if waiting else away
        if not how:
            return works(asked)
        recorded, status, reason, after = FAILURES[how]
        if how in ("claimed", "never") and row != "ReportExecution":
            self.named.add(named)
            self.refused.setdefault(named, set()).add(
                ops.PlacementEvent.Name(asked.event) if row == "ReportPlacement" else row
            )
        if recorded:
            works(asked)
        raise raised(status, reason, after)

    def _keyed(self, asked: Any, answer: Any) -> Any:
        key, said = asked.idempotency_key, asked.SerializeToString(deterministic=True)
        if not key:
            return answer()
        if key in self.keys:
            before, held = self.keys[key]
            if before != said:
                raise CommandRefused(
                    "ReportExecution",
                    "held with another request",
                    sidecar_pb2.REFUSAL_REASON_IDEMPOTENCY_CONFLICT,
                )
            return held
        self.keys[key] = (said, answer())
        return self.keys[key][1]

    def _fact(self, asked: Any) -> Any:
        if self.unmapped:
            return ops.ReportExecutionResult(unplaced=ops.UnplacedFact())
        return self._keyed(asked, lambda: self._execute(asked))

    def _execute(self, asked: Any) -> Any:
        answered = super()._executed(asked)
        held = self.executions[-1]
        held.price.CopyFrom(asked.price)
        held.last_change.CopyFrom(
            ops.JournalRef(partition="book", sequence=len(self.executions))
        )
        answered.execution.CopyFrom(held)
        if held.placement_id:
            self.shown(held.placement_id)
        return answered

    def _all_shown(self) -> None:
        for pid in self.held_state:
            self.shown(pid)

    def _read(self, asked: Any) -> Any:
        # Never behind what it has shown this process.
        whole = self.executions
        self.reached = max(self.reached, len(whole) - self.behind)
        self.executions = whole[: self.reached]
        self._all_shown()
        try:
            if asked.cursor == "the rest":
                self.between, between = None, self.between
                between()
                listed = ops.ListOrdersResult()
                listed.watermark.partitions.add(partition="book")
            else:
                listed = self._listed(asked)
                if self.between is not None and not asked.account_id:
                    listed.next_cursor = "the rest"
            self._since(asked, listed)
            if self.narrows:
                # As a sidecar answers a plugin of the connectivity role alone
                # (`typed.rs`, `directed_orders`).
                mine = [e for e in listed.executions if e.placement_id]
                del listed.executions[:]
                listed.executions.extend(mine)
            listed.watermark.partitions[0].sequence = len(self.executions)
            self.gives(p for o in listed.orders for p in o.placements)
            return listed
        finally:
            self.executions = whole
            self._all_shown()

    def _since(self, asked: Any, listed: ops.ListOrdersResult) -> None:
        """The page's mark, where the book stands at this page's read; and of
        a read since one, only the orders changed after it."""
        for order in self.orders:
            for held in order.placements:
                pid, now = held.placement_id, held.SerializeToString(deterministic=True)
                if self.last_read.get(pid) != now:
                    self.journal += 1
                    self.last_read[pid], self.changed[pid] = now, self.journal
        if asked.HasField("since"):
            at = {p.partition: p.sequence for p in asked.since.partitions}.get("placements", 0)
            new = [
                o for o in listed.orders
                if any(self.changed[p.placement_id] > at for p in o.placements)
            ]  # fmt: skip
            del listed.orders[:]
            listed.orders.extend(new)
        listed.watermark.partitions.add(partition="placements", sequence=self.journal)

    def _dated(self, asked: Any) -> Any:
        if self.undated:
            self.undated -= 1
            return ops.ComputeDateResult(outcome=ops.DATE_OUTCOME_CALENDAR_NOT_HELD)
        return testing.settled()

    def _in_force(self, asked: Any) -> Any:
        """One a page."""
        at = int(asked.cursor or 0)
        return ops.ListTradingInstructionsResult(
            instructions=self.instructions[at : at + 1],
            next_cursor=str(at + 1) if at + 1 < len(self.instructions) else "",
            watermark=ops.Watermark(
                partitions=[
                    ops.PartitionSequence(partition="control", sequence=self.instructed)
                ]
            ),
        )

    def _event(self, asked: Any) -> Any:
        if self.unmapped:
            return ops.ReportPlacementResult(unplaced=ops.UnplacedFact())
        return self._keyed(asked, lambda: self._moved(asked))

    def _moved(self, asked: Any) -> Any:
        pid, event = asked.placement_id, asked.event
        # Only a live placement ends rejected: an accept's never does.
        accepts = pid.startswith("PLC-02")
        rejects = event == ops.PLACEMENT_EVENT_REJECTED
        if event in ENDS and not (rejects and (accepts or self.refuses_a_change(asked))):
            self.ends[pid] += 1
            unsent = self.pending_changes(pid) and not self.exchange.on(pid)
            if asked.rejection_reason == ops.REJECTION_REASON_UNSUPPORTED and not unsent:
                # Every one is of a type and in an account the venue offers.
                self.wrong.append(f"{pid}: rejected as one the venue does not take")
            if self.stands(placement=pid)[0] != self.stated(pid)[0]:
                self.wrong.append(f"{pid}: its end before its fills")
        self.refused.get(pid, set()).discard(ops.PlacementEvent.Name(event))
        pending = self.pending_changes(pid)
        if pending and self.refuses_a_change(asked):
            crq = pending[-1].change_request_id
            if crq not in self.given:
                self.closed_first.add(crq)
            if pid in self.trader.working and crq not in self.trader.working[pid].changes:
                # Not taken up when this refusal, another request's, was told.
                self.closed_by_another.add(crq)
            if asked.rejection_reason == ops.REJECTION_REASON_UNSUPPORTED:
                self.unsupported.add(crq)
            else:
                self.exchange.refusals[pid] -= 1
                if self.exchange.refusals[pid] < 0:
                    self.wrong.append(f"{pid}: a refusal told that the venue never gave")
        if pending and self.refuses_a_change(asked) and self.exceeds(pid):
            held = {e.execution_id for e in self._standing() if e.placement_id == pid}
            self.taken_back[pending[-1].change_request_id] = held
        return ops.ReportPlacementResult(placement=self.reported(asked))

    def exceeds(self, pid: str) -> bool:
        """Whether it holds more of a placement's fills than the venue does."""
        return self.placement_filled(pid) > self.stated(pid)[0]

    def _requested(self, asked: Any) -> Any:
        if self.unmapped:
            raise raised(STATUS.PERMISSION_DENIED)

        def opened() -> Any:
            pid = asked.placement_id
            if self.ends[pid]:
                self.wrong.append(f"{pid}: a stop's request after its end")
            self.asked += 1
            self.of(pid).change_requests.add(
                change_request_id=f"CRQ-stop-{self.asked}",
                outcome=PENDING,
                placement_change=asked.change,
                # As core records who asked: `venue_actor`, for the plugin.
                entry=ops.EntryMeta(
                    actor=ops.Actor(venue=ops.VenueActor(instance_id=self.instance))
                ),
            )
            return ops.RequestPlacementChangeResult()

        return self._keyed(asked, opened)

    def stands(self, *, placement: str = "", order: str = "") -> tuple[Decimal, Decimal]:
        """What the book holds filled, and paid, on a placement or on a venue
        order."""
        gone = {e.supersedes for e in self.executions if e.supersedes}
        filled = paid = Decimal(0)
        for each in self.executions:
            mine = each.placement_id == placement if placement else each.venue_order_id == order
            if mine and each.execution_id not in gone:
                quantity = as_decimal(each.quantity)
                filled += quantity
                paid += quantity * as_decimal(each.price.amount)
        return filled, paid

    def stated(self, pid: str) -> tuple[Decimal, Decimal]:
        each = [o.total() for o in self.exchange.true.values() if o.placement == pid]
        return sum((f for f, _ in each), Decimal(0)), sum((p for _, p in each), Decimal(0))

    def followed(self, oid: str) -> bool:
        """Whether the book holds what the venue states filled on an order."""
        order = self.exchange.true[oid]
        if order.placement:
            return self.stands(placement=order.placement)[0] == self.stated(order.placement)[0]
        return self.stands(order=oid)[0] == order.total(order.history)[0]

    def restarted(self) -> None:
        """Another process, on the storage the last one kept."""
        kept = connectivity.Watched(None)
        kept.since = dict(self.watched.since)
        for oid, order in self.watched.orders.items():
            kept.orders[oid] = Originated.of(json.loads(json.dumps(order.held())))
        self.watched, self.reached = kept, 0
        self.given.clear()
        self.trader = self.make()
        self.trader.started.clear()


#: What the venue's replace counts, one a sequence by its seed: as declared
#: ("" for not), as it truly is, and whether an unchanged quantity is left out.
