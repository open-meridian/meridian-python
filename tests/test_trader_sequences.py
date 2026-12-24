"""The connectivity `Trader` held to generated sequences: a venue, a book and
the client between them in memory, each step drawn from a fixed seed. Once the
faults stop and enough polls have passed, whatever the sequence was:

- the book holds, per order, what the venue says is filled, at its average;
- what a placement has open in the book is what works at the venue;
- each order's end is reported once, and none before its fills;
- none is rejected as one the venue does not take, since it takes each;
- a cancel the `ems` asked for was answered by the venue, or its order is over;
- an acknowledgement and a replacement the venue made are in the book;
- under a trading stop no order the Trader placed still works at the venue,
  the book's faults going on or not;
- nothing was raised out of a delivery.

And after every step: what the venue has filled and working is never more than
was ordered, and the book has no more filled than the venue ever said.

The book works out what is open and free as core does (`orders_as_core.py`), and
an `ems` places whatever it shows free at once: an order ended there too soon is
placed twice. What the book refused for good is excused only of what that fact
would have told, and only while the page names the placement or it is over.

A sequence draws which steps and faults it uses, so few faults meet in one
and a failing one is short. `SEQUENCES=<n> SEED=<first>` runs others,
and a failure prints its seed and steps.

Kept out as known faults, each with a seed that shows it: `KNOWN`. Kept out
since the Trader cannot tell them from the venue's cumulative figures and the
book as it reads it:

- a price corrected with the quantity unchanged (so nothing prints on an order
  after a fill is taken back until the book has followed);
- a fill taken back other than the last, which the Trader takes back first; one
  taken back from an order cancelled or let go, or from below what an accept
  moved;
- an order listed no more before the book names it, or before the book has its
  end and then a new process;
- a new process before the account's first read: an outside order passed over
  there, while a send is still to be said unknown, is history by its fill's
  time alone, and the Trader's clock stands still here;
- a person entering by hand a fill the book kept unplaced.

Not modelled: requests for quotes, a replace that changes the quantity (see
`test_trader_replaces.py`), a pause, sells, a second account, charges, and
orders good only at once.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from meridian import CommandRefused, MeridianError
from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import connectivity
from meridian.roles.connectivity import (
    Fill,
    Originated,
    Sent,
    VenueOrder,
    VenueRefused,
    VenueUnanswered,
    _trader,
    testing,
)
from meridian.roles.connectivity._telling import REFUSED_MOST
from meridian.roles.connectivity._trader import ENDED_POLLS
from meridian.suites import Recorder
from meridian.v1 import sidecar_pb2
from orders_as_core import APPLIED, ENDS, NONE, PENDING, UNKNOWN, Ledger, placement_state_live
from test_connectivity_trader import FakeVenue, Rig
from trader_failures import FAILURES, NO_ANSWER, STATUS, VENUE_FAILS, raised

SEQUENCES = int(os.environ.get("SEQUENCES", "10000"))
SEED = int(os.environ.get("SEED", "1"))
STEPS = 14
#: How many placements the `ems` makes in one sequence.
PLACED_MOST = 9
#: Polls enough, once nothing fails, for anything still owed to be settled.
QUIET = 8
#: The venue's figures are rounded to this many places, whichever is drawn.
PLACES = (2, 4, 8, 8)

REPLACE = ops.PLACEMENT_CHANGE_KIND_REPLACE
TIFS = (ops.TIME_IN_FORCE_DAY, ops.TIME_IN_FORCE_GOOD_TILL_CANCELLED)
WORKS = ("open", "partially_filled", "suspended", "done", "odd")


@dataclass
class Printed:
    """What truly happened to one venue order: each print, those before the
    Trader first read the account, and whether it was sent by the Trader."""

    placement: str = ""
    prints: list[tuple[Decimal, Decimal]] = field(default_factory=list)
    history: int = 0
    filled_polls: int = 0
    taken_back: bool = False
    #: When it last filled, as the venue states it changed.
    at: Any = None
    #: The most the venue has stated filled on it, its history left out.
    highest: Decimal = Decimal(0)

    def total(self, first: int = 0) -> tuple[Decimal, Decimal]:
        prints = self.prints[first:]
        return (
            sum((q for q, _ in prints), Decimal(0)),
            sum((q * p for q, p in prints), Decimal(0)),
        )


class Exchange(FakeVenue):
    """The venue: `held` is what it lists, `true` what happened.

    A replace makes a new order naming the one it replaced, as Alpaca documents
    (docs.alpaca.markets/reference/patchorderbyorderid-1), or changes the
    order in place. That a new order lists the rest, none of it filled, and
    that a quantity no more than has filled is refused, no broker's
    documentation read says."""

    statuses = {
        **FakeVenue.statuses,
        "expired": connectivity.EXPIRED,
        "replaced": connectivity.REPLACED,
        "suspended": connectivity.SUSPENDED,
        "done": connectivity.DONE_FOR_DAY,
    }

    #: What the adapter declares: nothing, until a test or a sequence does.
    replace_quantity = ""
    quantity_left_out = False

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.true: dict[str, Printed] = {}
        self.dropped: dict[str, VenueOrder] = {}
        self.tick = 0
        self.unread = 0
        self.read = False
        #: Whether a read now is a poll's, not one before a replace.
        self.polled = True
        self.seen: set[str] = set()
        self.new_orders = False
        self.places = 8
        #: How the next calls to each fail, in turn.
        self.fails: dict[str, list[str]] = {}
        #: The call whose reply is held, and that it is.
        self.hold = ""
        self.holding = asyncio.Event()
        self.release = asyncio.Event()
        #: Whether a cancel taken leaves the order working a while, and those
        #: it does.
        self.slow = False
        self.cancelling: list[str] = []
        #: A stop the Trader has heard, and what it sent all the same.
        self.stopped = False
        self.wrong: list[str] = []
        #: The placements it was asked of and never answered, having done
        #: nothing: what became of them stays unknown, and named.
        self.lost: set[str] = set()
        #: Whether a cancel taken may never be carried out, and those not.
        self.forgets = False
        self.forgotten: set[str] = set()
        #: What a quantity stated on a replace truly is, whatever the adapter
        #: declares: the order's `total`, or what it `leaves` to work.
        self.counts = "total"
        #: What each replace was asked with: the order, the figure stated (None
        #: where none was), and the listing the Trader gave.
        self.stated: list[tuple[str, Decimal | None, VenueOrder | None]] = []
        self.limits: set[Decimal | None] = set()
        #: The time in force each order works at, which no listing states.
        self.tifs: dict[str, int] = {}
        self.past: dict[str, list[VenueOrder]] = {}
        #: The placements a cancel was asked for by the `ems` that the venue
        #: has not answered since, having been asked: taken, or refused.
        self.unanswered: set[str] = set()

    async def _reply(self, call: str, works: Any, pid: str = "") -> Any:
        """The venue does what is asked, or not; its reply held, or lost."""
        failing = self.fails.get(call)
        taken, raises = VENUE_FAILS[failing.pop(0)] if failing else (True, None)
        done = works() if taken else None
        if not taken and pid:
            self.lost.add(pid)
        if self.hold == call:
            self.hold = ""
            self.holding.set()
            await self.release.wait()
        if raises is not None:
            raise raises()
        return done

    def catalogue(self, code: str) -> Any:
        """A limit order, for the day or until cancelled."""
        return ((ops.ORDER_TYPE_LIMIT, TIFS), *FakeVenue.catalogue(self, code)[1:])

    def _sends(self, what: str) -> None:
        if self.stopped:
            self.wrong.append(f"{what} sent under a stop")

    def at(self) -> Any:
        self.tick += 1
        return testing.NOW + timedelta(seconds=self.tick)

    async def accounts(self) -> Any:  # type: ignore[override]
        return await self._reply("accounts", lambda: FakeVenue.accounts(self))

    async def place(self, code: str, asked: Any) -> Any:  # type: ignore[override]
        self._sends(asked.placement_id)

        def placed() -> Any:
            order, key = FakeVenue.place(self, code, asked)
            self.true[order.order_id] = Printed(asked.placement_id)
            self.tifs[order.order_id] = asked.time_in_force
            return order, key

        return await self._reply("place", placed, asked.placement_id)

    async def orders(self, code: str) -> Any:  # type: ignore[override]
        if self.unread:
            self.unread -= 1
            raise VenueUnanswered("timed out", "")
        return await self._reply("orders", self._listed)

    def _listed(self) -> tuple[list[VenueOrder], str]:
        listed = [o for i, o in self.held.items() if i not in self.dropped]
        if not self.polled:
            return listed, self.keep("orders", {})
        if not self.read:
            self.read = True
            for order in self.true.values():
                if not order.placement:
                    order.history, order.highest = len(order.prints), NONE
        for oid, order in self.true.items():
            order.filled_polls += oid in self.held and self.held[oid].status == "filled"
        self.seen = {o.order_id for o in self.held.values() if not self.works(o.order_id)}
        return listed, self.keep("orders", {})

    def state(self, oid: str, *, last: bool = False, status: str = "") -> None:
        """The order as its prints leave it."""
        held, (filled, paid) = self.held[oid], self.true[oid].total()
        if not status:
            status = "filled" if filled == held.quantity else "partially_filled"
        at = self.at()
        self.seen.discard(oid)
        self.held[oid] = replace(
            held,
            filled=filled,
            average=round(paid / filled, self.places) if filled else None,
            last_fill=self.true[oid].prints[-1] if last else None,
            status=status,
            filled_at=at,
            updated_at=at,
        )
        self.past.setdefault(oid, []).append(self.held[oid])
        true = self.true[oid]
        true.highest = max(true.highest, true.total(true.history)[0])

    async def cancel(self, code: str, order_id: str) -> Any:  # type: ignore[override]
        self.asked.append(("cancel", order_id))
        pid = self.true[order_id].placement
        if not self.works(order_id):
            self.unanswered.discard(pid)
            raise VenueRefused("422", "Order is not open", "")

        def cancelled() -> str:
            if self.forgets:
                self.forgotten.add(order_id)
            elif self.slow:
                self.cancelling.append(order_id)
            else:
                self.state(order_id, status="canceled")
            return ""

        try:
            done = await self._reply("cancel", cancelled)
        except VenueRefused:
            self.unanswered.discard(pid)
            raise
        self.unanswered.discard(pid)
        return done

    def replaced(self, oid: str, left: Decimal | None = None, limit: Any = None) -> str:
        """The order replaced by a new one: for `left`, else what is left of
        it, nothing of it filled."""
        now = str(len(self.held) + 1)
        held, at = self.held[oid], self.at()
        left = (held.quantity or Decimal(0)) - held.filled if left is None else left
        self.true[now] = Printed(self.true[oid].placement)
        self.tifs[now] = self.tifs.get(oid, 0)
        self.held[now] = VenueOrder(now, "", "open", symbol="AAPL", side="buy", replaces=oid,
                                    quantity=left, limit=limit or held.limit, placed_at=at,
                                    updated_at=at)  # fmt: skip
        self.held[oid] = replace(held, status="replaced", replaced_by=now, updated_at=at)
        return now

    async def replace(self, code: str, order: Any, order_id: str, change: Any) -> Any:  # type: ignore[override]
        self._sends(f"a replace of {order_id}")
        if not self.live(order_id):
            raise VenueRefused("422", "Order is not open", "")
        held = self.held[order_id]
        left_out = self.quantity_left_out and not change.quantity_changed
        stated = None if self.replace_quantity == "none" or left_out else change.quantity
        self.stated.append((order_id, stated, order))
        self.limits.add(change.limit)

        def changed() -> Any:
            if stated is None:
                left = (held.quantity or NONE) - held.filled
            else:
                left = stated - held.filled if self.counts == "total" else stated
            if left <= 0:
                raise VenueRefused("422", "no more than has filled", "")
            if self.new_orders:
                new = self.replaced(order_id, left, change.limit)
                self.tifs[new] = change.time_in_force
                return self.held[new], ""
            self.tifs[order_id] = change.time_in_force
            now = replace(held, quantity=held.filled + left, limit=change.limit,
                          updated_at=self.at())  # fmt: skip
            self.held[order_id] = now
            return now, ""

        return await self._reply("replace", changed, self.true[order_id].placement)

    def not_replaceable(self, change: Any) -> str:
        return ""

    def priced(self, oid: str, limit: str) -> VenueOrder:
        """The order as listed, at another limit."""
        return replace(self.held[oid], limit=Decimal(limit), updated_at=self.at())

    def live(self, oid: str) -> bool:
        return self.held[oid].status in WORKS[:2] and oid not in self.dropped

    def works(self, oid: str) -> bool:
        """Whether it works at the venue, suspended or not."""
        return self.held[oid].status in WORKS and oid not in self.dropped

    def left(self, oid: str) -> Decimal:
        """What still works of an order."""
        held = self.held[oid]
        return (held.quantity or NONE) - held.filled if self.works(oid) else NONE

    def on(self, pid: str) -> list[str]:
        """The orders a placement has had, the last it has now last."""
        return [oid for oid, order in self.true.items() if order.placement == pid]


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
            listed = self._listed(asked)
            if self.narrows:
                # As a sidecar answers a plugin of the connectivity role alone
                # (`typed.rs`, `directed_orders`).
                mine = [e for e in listed.executions if e.placement_id]
                del listed.executions[:]
                listed.executions.extend(mine)
            listed.watermark.partitions[0].sequence = len(self.executions)
            return listed
        finally:
            self.executions = whole
            self._all_shown()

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
            if asked.rejection_reason == ops.REJECTION_REASON_UNSUPPORTED:
                # Every one is of a type and in an account the venue offers.
                self.wrong.append(f"{pid}: rejected as one the venue does not take")
            if self.stands(placement=pid)[0] != self.stated(pid)[0]:
                self.wrong.append(f"{pid}: its end before its fills")
        self.refused.get(pid, set()).discard(ops.PlacementEvent.Name(event))
        return ops.ReportPlacementResult(placement=self.reported(asked))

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
        self.trader = self.make()
        self.trader.started.clear()


#: What the venue's replace counts, one a sequence by its seed: as declared
#: ("" for not), as it truly is, and whether an unchanged quantity is left out.
COUNTED = (
    ("", "total", True),
    ("total", "total", True),
    ("", "leaves", False),
    ("none", "total", False),
    ("leaves", "leaves", False),
    ("total", "total", False),
    ("", "total", False),
)
#: What a sequence may use, each drawn or not as a whole.
STEPS_OF = {
    "outside": ("outside",),
    "take back": ("take back",),
    "cancel": ("cancel", "end"),
    "replace": ("replace", "venue replaces"),
    "accept": ("accept", "accept"),
    "stop": ("stop", "stop", "lift", "missed"),
    "place": ("place",),
    "sends fail": ("sends fail", "place"),
    "accounts fail": ("accounts fail", "place"),
    "cancels fail": ("cancels fail", "cancels fail", "cancel"),
    "replaces fail": ("replaces fail", "replace"),
    "slow cancels": ("cancel", "settles", "settles"),
    "overlap": ("overlap", "overlap"),
    "update": ("update", "update"),
    "standing": ("standing", "standing", "rejects"),
    "outage": ("outage", "many polls"),
    "refused": ("refused", "many polls"),
    "restart": ("restart",),
    "drop": ("drop",),
    "facts fail": ("fact fails", "facts away"),
    "events fail": ("event fails",),
    "reads fail": ("read fails",),
    "behind": ("behind",),
    "undated": ("undated",),
    "unmapped": ("unmapped",),
    "first read fails": (),
    "no account": ("accept", "accept", "no reads", "stop"),
}
#: What is nothing without another.
NEEDS = {
    "accept": "outside",
    "no account": "outside",
    "drop": "cancel",
    "first read fails": "outside",
}


@dataclass
class Known:
    """A fault known and not fixed yet: what it is, the steps it needs, a seed
    that shows it and what is said of it there. A sequence keeps clear of it
    unless it is lifted."""

    what: str
    uses: tuple[str, ...]
    seed: int
    says: str


#: The numbers are the findings' of the review of 2026-12-23.
KNOWN = {
    "6": Known("a fill taken back from an order filled before a restart",
               ("restart", "take back"), 153, "booked 10, should be 4"),
    "narrowed": Known("a fill on no placement not answered, then a new process: no read has it",
                      ("outside", "facts fail", "restart"), 54, "no read shows it yet"),
    "behind": Known("a new process whose read lacks a fill, the order changed since",
                    ("behind", "restart", "cancel"), 172, "booked 6, the venue's highest 3"),
    "unknown": Known("a rejection where the book refused the outcome's resolving",
                     ("standing", "refused"), 832, "10 open in the book, 0 works"),
    "1741": Known("an order rejected with a change open",
                  ("standing", "replace"), 34, "10 open in the book, 0 works"),
}  # fmt: skip

#: Those fixed since, each with the seed that showed it and what was said.
FIXED = {
    "14603": Known("a replace refused while an unanswered one is open",
                   ("replaces fail", "replace", "overlap"), 2050,
                   "working at the venue of 10 ordered"),
    "successor": Known("a replace of a replacement asked for the placement's whole",
                       ("replace",), 21, "working at the venue of 10 ordered"),
    "own": Known("a stop's request read back as the `ems`'s: one refusal, told twice",
                 ("stop", "slow cancels"), 37, "working at the venue of 10 ordered"),
    "done": Known("an order done for the day, then a restart",
                  ("standing", "restart"), 209, "10 open in the book, 0 works"),
    "3": Known("a venue's own replacement carried only what it had left",
               ("replace",), 43, "working at the venue of 10 ordered"),
    "4": Known("a stop cancelled the order replaced, not the one that worked",
               ("replaces fail", "replace", "stop", "facts fail"), 153, "under a stop"),
    "unlisted": Known("a fill on no placement taken back, which no read lists",
                      ("outside", "take back"), 30, "should be 1"),
    "5": Known("a cancel the `ems` asked for and the venue did not answer",
               ("cancels fail",), 47, "a cancel asked for has no answer"),
    "8": Known("a cancel taken under a stop and never carried out, not named",
               ("stop",), 1, "works at the venue under a stop"),
    "7": Known("a placement heard while the venue's accounts could not be read",
               ("accounts fail",), 7, "rejected as one the venue does not take"),
}  # fmt: skip


class Sequence:
    """One sequence, from its seed."""

    def __init__(self, seed: int, *lifted: str) -> None:
        self.draw = random.Random(seed)
        #: The known faults this sequence may meet (`KNOWN`).
        self.lifted = lifted
        self.trace: list[str] = []
        self.exchange = Exchange(Rig.code)
        self.book = Book(Recorder("broker"), self.exchange)
        self.uses = {u for u in STEPS_OF if self.draw.random() < 0.2}
        self.uses |= {w for name in lifted for w in (KNOWN | FIXED)[name].uses}
        self.uses |= {NEEDS[u] for u in self.uses if u in NEEDS}
        self.steps = ["fill", "fill", "poll", "poll"]
        self.steps += [s for u in STEPS_OF if u in self.uses for s in STEPS_OF[u]]
        self.exchange.new_orders = self.draw.random() < 0.7
        self.exchange.unread = int("first read fails" in self.uses)
        self.last_stated = self.draw.random() < 0.5
        self.exchange.places = self.draw.choice(PLACES)
        #: Whether its stops are set on the account, or on the plugin.
        self.on_account = self.draw.random() < 0.5
        self.exchange.slow = "slow cancels" in self.uses
        self.exchange.forgets = self.lifts("8")
        counted = COUNTED[seed // 4 % len(COUNTED)]
        self.exchange.replace_quantity, self.exchange.counts = counted[:2]
        self.exchange.quantity_left_out = counted[2]
        self.book.narrows = bool(seed % 4)
        self.stopped = False
        self.requests = self.accepted = self.placed = 0
        #: The placements filled when a process before this one ended.
        self.over: set[str] = set()
        self.broken: list[str] = []

    def lifts(self, name: str) -> bool:
        return name in self.lifted

    # ── The steps ──

    def orders(self, **wanted: bool) -> list[str]:
        return [o for o in self.exchange.true if self.exchange.live(o)]

    def own(self) -> list[str]:
        """Those a placement of this Trader's own sent."""
        return [o for o, t in self.exchange.true.items() if t.placement[:6] == "PLC-01"]

    async def step(self, name: str) -> None:
        done = await getattr(self, name.replace(" ", "_"))()
        if done is not False:
            self.trace.append(f"{name} {done or ''}".strip())
        await self.place_free()
        self.hold(name)

    async def place_free(self) -> None:
        """An `ems` that places whatever the book shows free, at once."""
        for order in list(self.book.orders):
            free = self.book.idle(order)
            if order.placements[0].placement_id[:6] != "PLC-01" or free <= 0:
                continue
            if len(self.book.held_state) < PLACED_MOST:
                pid = await self.opened(order, free)
                self.trace.append(f"  {free} free, placed again as {pid[-2:]}")

    async def opened(self, order: ops.Order | None, quantity: Decimal) -> str:
        """A placement of an order, or of a new one, recorded and heard."""
        self.placed += 1
        pid = f"PLC-01JAE{self.placed:021d}"
        held = self.book.placement(pid, quantity=str(quantity))
        if order is None:
            order = testing.order_of(held)
            del order.placements[:]
            self.book.orders.append(order)
        held.order_id = order.order_id
        await self.hear(self.book.placement_opened(order, held))
        return pid

    def hold(self, after: str) -> None:
        """What holds at every step: the venue never has more filled and
        working than was ordered, and the book never more filled than the
        venue has stated at its highest. The first to break is kept."""
        book, exchange = self.book, self.exchange
        if self.broken:
            return
        for order in book.orders:
            mine = [o for p in order.placements for o in exchange.on(p.placement_id)]
            if order.placements[0].placement_id[:6] != "PLC-01":
                continue
            filled = sum((exchange.true[o].total()[0] for o in mine), NONE)
            works = sum((exchange.left(o) for o in mine), NONE)
            if filled + works > as_decimal(order.quantity):
                self.broken.append(
                    f"{order.order_id}: {filled} filled and {works} working at the venue "
                    f"of {as_decimal(order.quantity)} ordered, after {after}"
                )
        for oid, true in exchange.true.items():
            if (booked := book.stands(order=oid)[0]) > true.highest:
                self.broken.append(
                    f"order {oid}: booked {booked}, the venue's highest {true.highest}, "
                    f"after {after}"
                )

    async def fill(self) -> Any:
        ready = [
            o for o in self.orders()
            if not self.exchange.true[o].taken_back or self.book.followed(o)
        ]  # fmt: skip
        ready = [
            o for o in ready if self.exchange.held[o].quantity != self.exchange.held[o].filled
        ]
        if not ready:
            return False
        oid = self.draw.choice(ready)
        order, held = self.exchange.true[oid], self.exchange.held[oid]
        left = int((held.quantity or Decimal(0)) - held.filled)
        quantity = left if self.draw.random() < 0.2 else self.draw.randint(1, left)
        price = Decimal(self.draw.randint(2280, 2320)) / 10
        order.prints.append((Decimal(quantity), price))
        order.taken_back = False
        self.exchange.state(oid, last=self.last_stated)
        order.at = self.exchange.held[oid].updated_at
        return f"{oid}: {quantity} at {price}, {self.exchange.held[oid].filled} filled"

    async def take_back(self) -> Any:
        ready = []
        for oid, order in self.exchange.true.items():
            filled = self.exchange.held[oid].status == "filled"
            late = filled and (
                order.filled_polls >= ENDED_POLLS - 1 or not self.book.followed(oid)
            )
            if (
                len(order.prints) > order.history
                and not late
                and (order.taken_back or self.book.followed(oid))
                and (filled or self.exchange.live(oid))
                and oid not in self.exchange.dropped
                and not (self.accepted and not order.placement.startswith("PLC-01"))
                and (self.lifts("6") or order.placement not in self.over)
            ):
                ready.append(oid)
        if not ready:
            return False
        oid = self.draw.choice(ready)
        order = self.exchange.true[oid]
        quantity, price = order.prints.pop()
        kept = self.draw.randrange(int(quantity))
        if kept:
            order.prints.append((Decimal(kept), price))
        order.taken_back, order.filled_polls = True, 0
        self.exchange.state(oid)
        return f"{oid}: {quantity} to {kept}, {self.exchange.held[oid].filled} filled"

    async def poll(self) -> None:
        try:
            await self.book.trader.poll()
        except MeridianError as failed:
            self.trace.append(f"  the poll stopped: {failed}")

    async def hear(self, placement: ops.Placement) -> None:
        try:
            await self.book.hear(placement)
        except MeridianError as failed:
            self.book.wrong.append(f"raised out of a delivery: {failed}")

    async def place(self) -> Any:
        if len(self.book.orders) >= 4:
            return False
        return await self.opened(None, Decimal(10))

    async def outside(self) -> Any:
        if sum(not o.placement for o in self.exchange.true.values()) >= 2:
            return False
        oid = str(len(self.exchange.held) + 1)
        at = self.exchange.at()
        self.exchange.true[oid] = Printed()
        self.exchange.held[oid] = VenueOrder(oid, "", "open", symbol="AAPL", side="buy",
                                             quantity=Decimal(20), updated_at=at)  # fmt: skip
        if self.draw.random() < 0.7:
            self.exchange.true[oid].prints.append((Decimal(2), Decimal(200)))
            self.exchange.state(oid)
        return oid

    async def end(self) -> Any:
        """The venue ends an order on its own."""
        ready = self.orders()
        if not ready:
            return False
        oid, status = self.draw.choice(ready), self.draw.choice(["canceled", "expired"])
        self.exchange.state(oid, status=status)
        return f"{oid} {status}"

    async def _ask(self, kind: Any, **change: Any) -> Any:
        ready = [
            p for o in self.book.orders for p in o.placements
            if p.status.state == ops.PLACEMENT_STATE_WORKING
            and p.placement_id.startswith("PLC-01")
            and p.venue_order_id in self.exchange.held
            and self.exchange.live(p.venue_order_id)
        ]  # fmt: skip
        if not ready:
            return False
        held = self.draw.choice(ready)
        self.requests += 1
        if kind == ops.PLACEMENT_CHANGE_KIND_CANCEL:
            self.exchange.unanswered.add(held.placement_id)
        asked = testing.asking(held, kind, f"CRQ-{self.requests}", **change)
        held.CopyFrom(asked)
        await self.hear(held)
        return held.placement_id[-2:]

    async def cancel(self) -> Any:
        return await self._ask(ops.PLACEMENT_CHANGE_KIND_CANCEL)

    async def replace(self) -> Any:
        limit = testing.money(str(231 + self.requests))
        return await self._ask(ops.PLACEMENT_CHANGE_KIND_REPLACE, limit_price=limit)

    async def venue_replaces(self) -> Any:
        ready = [
            o for o in self.orders()
            if self.exchange.true[o].placement.startswith("PLC-01")
        ]  # fmt: skip
        if not ready:
            return False
        oid = self.draw.choice(ready)
        return f"{oid} by {self.exchange.replaced(oid)}"

    async def accept(self) -> Any:
        """A person accepts every fill of an outside order still on no
        placement, heard now or left to the next read."""
        for oid, order in self.exchange.true.items():
            gone = {e.supersedes for e in self.book.executions}
            fills = [
                e for e in self.book.executions
                if e.venue_order_id == oid and not e.placement_id
                and not e.supersedes and e.execution_id not in gone
            ]  # fmt: skip
            if order.placement or not fills or not self.book.followed(oid):
                continue
            self.accepted += 1
            pid = f"PLC-02JAE0000000000000000000{self.accepted}"
            # Its entry comes after its fills': a read that shows it shows them.
            self.book.reached = len(self.book.executions)
            for each in fills:
                each.placement_id, each.state = pid, ops.EXECUTION_STATE_MATCHED
            held = self.book.placement(
                pid, state=ops.PLACEMENT_STATE_FILLED, venue_order_id=oid,
                quantity=str(sum((as_decimal(e.quantity) for e in fills), NONE)),
            )  # fmt: skip
            self.book.orders.append(testing.order_of(held))
            # Filled by its fills alone: core opens each one queued.
            self.book.held_state[pid] = ops.PLACEMENT_STATE_QUEUED
            if "no account" in self.uses:
                # Its order names it, once the book can be read.
                held = self.book.of(pid)
                held.account_id = ""
            if self.draw.random() < 0.8:
                await self.hear(held)
            return f"{oid}: {len(fills)} fills on {pid}"
        return False

    async def instruct(self, stop: bool, *, heard: bool = True) -> None:
        """This plugin's instruction set in the book, and heard or not."""
        self.book.instructed += 1
        self.stopped = stop
        now = ops.TradingInstruction(
            target=ops.TradingInstructionTarget(account_id=testing.ACCOUNT)
            if self.on_account
            else ops.TradingInstructionTarget(instance_id=self.book.instance),
            value=ops.TRADING_INSTRUCTION_VALUE_STOP
            if stop
            else ops.TRADING_INSTRUCTION_VALUE_ACTIVE,
            entry=ops.EntryMeta(entry_id=f"ENT-stop-{self.book.instructed}"),
            last_change=ops.JournalRef(partition="control", sequence=self.book.instructed),
        )
        self.book.instructions[2:] = [now] if stop else []
        if not heard:
            self.exchange.stopped = False
            return
        # From the moment it is heard; a lift, from the moment it is set.
        self.exchange.stopped = stop
        event = ops.TradingInstructionChangedEvent(instruction=now)
        try:
            await self.book.trader.on_trading_instruction_changed(
                SimpleNamespace(message=event)
            )
        except MeridianError as failed:
            self.book.wrong.append(f"raised out of a delivery: {failed}")

    async def stop(self) -> Any:
        """Set, or set again."""
        await self.instruct(True)

    async def lift(self) -> Any:
        if not self.stopped:
            return False
        await self.instruct(False)
        return None

    async def missed(self) -> Any:
        """One set or lifted while the stream was closed, then it opens."""
        stop = not self.stopped
        await self.instruct(stop, heard=False)
        self.book.trader._stream_opened()
        return "set" if stop else "lifted"

    # ── The venue's own failures ──

    async def sends_fail(self) -> Any:
        return self._venue_fails("place")

    async def accounts_fail(self) -> Any:
        return self._venue_fails("accounts", 3)

    async def cancels_fail(self) -> Any:
        return self._venue_fails("cancel", 3)

    async def replaces_fail(self) -> Any:
        return self._venue_fails("replace")

    def _venue_fails(self, call: str, most: int = 1) -> str:
        ways = ["refused", "unanswered"] if call == "accounts" else sorted(VENUE_FAILS)
        how, times = self.draw.choice(ways), self.draw.randint(1, most)
        self.exchange.fails.setdefault(call, []).extend([how] * times)
        return f"{call} {how} x{times}"

    async def settles(self) -> Any:
        """A cancel the venue took is made, or refused on its stream."""
        if not self.exchange.cancelling:
            return False
        oid = self.exchange.cancelling.pop(0)
        if not self.exchange.works(oid):
            return False
        pid = self.exchange.true[oid].placement
        if not self._refusable(pid) or self.draw.random() < 0.5:
            self.exchange.state(oid, status="canceled")
            return f"{oid} cancelled"
        self.exchange.unanswered.discard(pid)
        await self._stream("order_cancel_rejected", self.exchange.held[oid], None)
        return f"{oid} refused"

    def _refusable(self, pid: str) -> bool:
        """Whether the venue may refuse a cancel it took, the known faults
        kept clear of."""
        book = self.book
        if not pid:
            return True
        # A placement the book never had acknowledged ends by a refusal.
        queued = book.of(pid).status.state == ops.PLACEMENT_STATE_QUEUED
        return self.lifts("14603") or not queued

    async def standing(self) -> Any:
        """An order suspended, done for the day, in a status not mapped, or
        working again."""
        ready = [o for o in self.exchange.true if self.exchange.works(o)]
        if not ready:
            return False
        oid = self.draw.choice(ready)
        if self.exchange.live(oid):
            status = self.draw.choice(WORKS[2:])
        else:
            status = "partially_filled" if self.exchange.held[oid].filled else "open"
        self.exchange.state(oid, status=status)
        return f"{oid} {status}"

    async def rejects(self) -> Any:
        """The venue rejects an order after taking it, no change of it ever
        asked for (kept out: see above)."""
        ready = [
            o
            for o in self.own()
            if self.exchange.live(o)
            and (
                self.lifts("1741")
                or self.book.instructed == 2
                and not self.book.of(self.exchange.true[o].placement).change_requests
            )
        ]
        if not ready:
            return False
        oid = self.draw.choice(ready)
        self.exchange.state(oid, status="rejected")
        return oid

    async def _stream(self, event: str, record: VenueOrder, fill: Fill | None) -> None:
        try:
            await self.book.trader.on_update(event, record, fill, "")
        except MeridianError as failed:
            self.book.wrong.append(f"raised out of an update: {failed}")

    async def update(self) -> Any:
        """The venue streams an order as it stands, or late, as it stood."""
        ready = [o for o in self.own() if self.exchange.past.get(o)]
        if not ready:
            return False
        oid = self.draw.choice(ready)
        late = self.draw.random() < 0.3
        record = self.draw.choice(self.exchange.past[oid]) if late else self.exchange.held[oid]
        prints, fill = self.exchange.true[oid].prints, None
        if prints and not late and record.filled_at == self.exchange.true[oid].at:
            fill = Fill(*prints[-1], record.filled_at)
        await self._stream("update", record, fill)
        return f"{oid} {record.status} {record.filled} filled{' late' if late else ''}"

    async def overlap(self) -> Any:
        """A call to the venue whose reply is held while others run."""
        call = self.draw.choice(["cancel", "replace", "place", "orders"])
        first = {"cancel": "stop" if self.draw.random() < 0.5 else "cancel"}.get(call, call)
        first = "poll" if call == "orders" else first
        others = self.draw.choices(
            ["stop", "lift", "missed", "fill", "end", "poll", "update", "standing"],
            k=self.draw.randint(1, 3),
        )
        if self.lifts("14603"):
            others = self.draw.choices(["replace", "poll"], k=2)
        if "stop" not in self.uses:
            others = [o for o in others if o not in ("stop", "lift", "missed")]
            first = "cancel" if first == "stop" else first
        venue = self.exchange
        venue.hold = call
        venue.holding.clear()
        venue.release.clear()
        doing = [asyncio.ensure_future(self.step(first))]
        for name in others:
            for _ in range(40):
                await asyncio.sleep(0)
            doing.append(asyncio.ensure_future(self.step(name)))
        for _ in range(40):
            await asyncio.sleep(0)
        held, venue.hold = venue.holding.is_set(), ""
        venue.release.set()
        await asyncio.gather(*doing)
        return f"{call} {'held' if held else 'not held'} during the last {len(doing)}"

    async def many_polls(self) -> None:
        for _ in range(REFUSED_MOST + 1):
            await self.poll()

    async def outage(self) -> Any:
        """The book fails with no code until it is over."""
        self.book.outage = not self.book.outage
        return "begins" if self.book.outage else "ends"

    async def refused(self) -> Any:
        """The book refuses by its code, or as malformed: a fill's or an
        event's, a few times or for long."""
        row = self.draw.choice(["ReportExecution", "ReportPlacement", "RequestPlacementChange"])
        how = "claimed" if row == "ReportExecution" else self.draw.choice(["claimed", "never"])
        times = 1 if how == "never" else self.draw.choice([1, 2, REFUSED_MOST + 2])
        self.book.failing.setdefault(row, []).extend([how] * times)
        return f"{row} {how} x{times}"

    async def restart(self) -> Any:
        """Another process, once the book holds what a filled order's fills
        are (it is not read again after)."""
        if any(
            (self.exchange.held[oid].status == "filled" or order.taken_back)
            and not self.book.followed(oid)
            for oid, order in self.exchange.true.items()
        ):
            return False
        if any(
            not self.book.followed(oid)
            or self.book.ends[self.exchange.true[oid].placement] == 0
            for oid in self.exchange.dropped
            if self.exchange.true[oid].placement or not self.book.followed(oid)
        ):
            return False
        sent = any(o.sent for o in self.book.trader.watched.orders.values())
        if self.book.narrows and sent and not self.lifts("narrowed"):
            return False
        # A read behind is of one fact, of an order that has not changed since:
        # what is derived again has the ID it was sent under.
        same = all(
            order.at == self.exchange.held[oid].updated_at and self.book.followed(oid)
            for oid, order in self.exchange.true.items()
            if order.prints
        )
        # And its first poll sends that, nothing in its way.
        clear = not (
            self.book.undated
            or self.book.unmapped
            or self.book.away
            or any(self.book.failing.values())
            or self.exchange.unread
            # A stop read at its start cancels, which changes the order; so
            # does a change asked for and still open.
            or "stop" in self.uses
            or any(self.book.pending_changes(pid) for pid in self.book.held_state)
        )
        if self.book.outage or not self.exchange.read:
            return False
        states = {pid: self.book.placement_state(pid) for pid in self.book.held_state}
        over = {p for p, s in states.items() if s == ops.PLACEMENT_STATE_FILLED}
        if any(
            self.book.of(p).venue_order_id != (self.exchange.on(p) or [""])[-1] for p in over
        ) and not self.lifts("6"):
            # Its order is not known for the plugin's own again.
            return False
        self.over |= over
        same = (same and clear) or self.lifts("behind")
        self.book.behind = min(self.book.behind, 1) if same else 0
        self.book.restarted()
        if "stop" in self.uses and self.draw.random() < 0.3:
            # Heard, or missed, before the start is over.
            await self.instruct(True, heard=self.draw.random() < 0.5)
            self.book.trader._stream_opened()
        for _ in range(99):
            try:
                await self.book.trader.start()
                break
            except MeridianError:
                self.book.trader.working.clear()
        self.book.trader.started.set()
        # What it derives from a read behind has the ID the fill was sent
        # under only while the venue has not moved on.
        await self.poll()
        return None

    async def drop(self) -> Any:
        """An order ended is listed no more, once it was read as ended."""
        for oid, held in self.exchange.held.items():
            if oid in self.exchange.dropped or held.status not in ("canceled", "expired"):
                continue
            if oid not in self.exchange.seen:
                await self.poll()
            if oid not in self.exchange.seen:
                return False
            named = {p.venue_order_id for o in self.book.orders for p in o.placements}
            if self.exchange.true[oid].placement and oid not in named:
                # What replaced an order still read is not listed no more.
                return False
            self.exchange.dropped[oid] = held
            return oid
        return False

    def _fails(self, row: str, most: int = 2) -> str:
        how = self.draw.choice(NO_ANSWER)
        times = self.draw.randint(1, most)
        self.book.failing.setdefault(row, []).extend([how] * times)
        return f"{row} {how} x{times}"

    async def fact_fails(self) -> Any:
        return self._fails("ReportExecution")

    async def event_fails(self) -> Any:
        return self._fails(self.draw.choice(["ReportPlacement", "RequestPlacementChange"]))

    async def read_fails(self) -> Any:
        how = self.draw.choice(["timed out", "refused, no code"])
        row = self.draw.choice(["ListOrders", "ListOrders", "ComputeDate"])
        times = self.draw.choice([1, 1, 2, 3, ENDED_POLLS + 2])
        self.book.failing.setdefault(row, []).extend([how] * times)
        return f"{row} {how} x{times}"

    async def no_reads(self) -> Any:
        """The book's orders, and so an order's account, are not read."""
        times = self.draw.choice([1, 2, ENDED_POLLS + 2])
        self.book.failing.setdefault("ListOrders", []).extend(["timed out"] * times)
        return f"x{times}"

    async def facts_away(self) -> Any:
        """One order's facts fail until told otherwise."""
        if self.book.away:
            self.book.away.clear()
            return "no more"
        order = self.draw.choice(list(self.exchange.true) or ["1"])
        named = self.exchange.true[order].placement if order in self.exchange.true else ""
        how = self.draw.choice(["refused, no code", "overloaded", "reply lost"])
        self.book.away[named or order] = how
        return f"{named or order} {how}"

    async def behind(self) -> Any:
        self.book.behind = 0 if self.book.behind else self.draw.randint(1, 2)
        return str(self.book.behind)

    async def undated(self) -> Any:
        self.book.undated = self.draw.randint(1, 4)
        return str(self.book.undated)

    async def unmapped(self) -> Any:
        self.book.unmapped = not self.book.unmapped
        return str(self.book.unmapped)

    # ── What must hold ──

    async def run(self) -> list[str]:
        await self.book.trader.start()
        await self.place()
        if self.draw.random() < 0.3:
            await self.place()
        if "outside" in self.uses and self.draw.random() < 0.8:
            await self.step("outside")
        await self.poll()
        for _ in range(STEPS):
            await self.step(self.draw.choice(self.steps))
        book = self.book
        self.trace.append("the venue's faults stop")
        self.exchange.fails.clear()
        self.exchange.unread = 0
        self.exchange.slow = self.exchange.forgets = False
        for oid in self.exchange.cancelling:
            if self.exchange.works(oid):
                self.exchange.state(oid, status="canceled")
        for oid in self.exchange.true:
            if self.exchange.held[oid].status == "odd":
                filled = self.exchange.held[oid].filled
                self.exchange.state(oid, status="partially_filled" if filled else "open")
        for _ in range(QUIET if self.exchange.stopped else 0):
            await self.poll()
        self.hold("the venue's faults")
        found = [f"{each}, the book's faults going on" for each in self.unstopped()]
        self.trace.append("the book's faults stop")
        book.outage = False
        book.failing.clear()
        book.away.clear()
        book.behind = book.undated = 0
        book.unmapped = False
        for _ in range(QUIET):
            await self.poll()
        self.hold("the faults")
        found += [*self.unstopped(), *self.found()]
        return [*self.broken, *found, *book.wrong, *self.exchange.wrong]

    def unstopped(self) -> Iterator[str]:
        """What works at the venue under a stop the Trader has heard, though
        the venue takes every cancel. Being named excuses only an order whose
        cancel the venue took and never carried out."""
        exchange, error = self.exchange, self.book.trader.shown.error
        if not exchange.stopped:
            return
        for oid, order in exchange.true.items():
            if not order.placement or not exchange.works(oid):
                continue
            if oid not in exchange.forgotten or order.placement not in error:
                yield f"{order.placement}: order {oid} works at the venue under a stop"

    def found(self) -> Iterator[str]:
        """At rest: the book and the venue agree, but for what the book
        refused for good, which the page names."""
        book, exchange, error = self.book, self.exchange, self.book.trader.shown.error
        for held in [p for o in book.orders for p in o.placements]:
            pid = held.placement_id
            if not pid.startswith("PLC-01"):
                continue
            lost = {e.removeprefix("PLACEMENT_EVENT_") for e in book.refused.get(pid, ())}
            # Named until the book has its end, or has it filled.
            over = not placement_state_live(book.placement_state(pid))
            # Filled once, its refusals are forgotten, a bust or not.
            over = over or any(e.supersedes for e in book.executions if e.placement_id == pid)
            lost = lost if pid in error or over else set()
            unknown, mine = book.condition(pid, UNKNOWN), exchange.on(pid)
            if not mine:
                queued = held.status.state == ops.PLACEMENT_STATE_QUEUED
                told = unknown or self.stopped or lost & {"REJECTED", "OUTCOME_UNKNOWN"}
                if queued and not told:
                    yield f"{pid}: neither sent, nor said rejected or unknown"
                continue
            yield from self._differs(pid, book.stands(placement=pid), book.stated(pid), mine)
            last = exchange.held[mine[-1]]
            ended = int(last.status in ("canceled", "expired", "rejected"))
            untold = (
                ended and not book.ends[pid] and lost & {"CANCELLED", "EXPIRED", "REJECTED"}
            )
            works = sum((exchange.left(o) for o in mine), NONE)
            if works and pid in exchange.unanswered and not exchange.forgotten & {*mine}:
                yield f"{pid}: a cancel asked for has no answer, and is asked no more"
            stuck = unknown and ended and book.ends[pid] and "OUTCOME_RESOLVED" in lost
            if stuck and pid not in error:
                yield f"{pid}: its outcome unknown in the book for good, and not named"
            if stuck and not self.lifts("unknown"):
                continue
            if book.placement_open(pid) != works and not untold:
                yield f"{pid}: {book.placement_open(pid)} open in the book, {works} works"
            never = last.status == "rejected" and not last.filled
            unnamed = lost & {"ACKNOWLEDGED", "REPLACED", "RESTATED"}
            if held.venue_order_id != last.order_id and not never and not unnamed:
                yield f"{pid}: the book has order {held.venue_order_id!r}, not {last.order_id}"
            if book.ends[pid] != ended and not untold:
                yield f"{pid}: its end reported {book.ends[pid]} times, should be {ended}"
            if unknown and "OUTCOME_RESOLVED" not in lost:
                yield f"{pid}: still said unknown"
            if ended and book.ends[pid] and book.pending_changes(pid):
                yield f"{pid}: a change left open on an ended placement"
            if held.status.state in ENDS.values() and not ended:
                yield f"{pid}: ended in the book and not at the venue"
        for oid, order in exchange.true.items():
            if not order.placement:
                yield from self._differs(
                    f"order {oid}", book.stands(order=oid), order.total(order.history), [oid]
                )
        for each in book.executions:
            # Two fills at 200 are an outside order's first.
            if not each.supersedes and not 199 <= as_decimal(each.price.amount) <= 233:
                yield f"a fill booked at {as_decimal(each.price.amount)}"
        # A replace taken is told once its order works again.
        stands = {t.placement for o, t in exchange.true.items()
                  if exchange.works(o) and not exchange.live(o)}  # fmt: skip
        named = set(re.findall(r"PLC-\w+", error))
        allowed = exchange.lost | stands | book.named
        for p in [p for o in book.orders for p in o.placements]:
            # A replace the book closed with the one before it, never sent.
            asked = [c for c in p.change_requests if c.placement_change.kind == REPLACE]
            for c in asked if exchange.on(p.placement_id) else ():
                limit = as_decimal(c.placement_change.limit_price.amount)
                if c.outcome == APPLIED and limit not in exchange.limits:
                    allowed.add(p.placement_id)
                    works = placement_state_live(book.placement_state(p.placement_id))
                    works = works and c is asked[-1] and "restart" not in self.uses
                    if works and c.change_request_id not in error:
                        yield f"{c.change_request_id}: closed, never sent, and not named"
        # Its cancel taken and never carried out.
        allowed |= {
            p.placement_id
            for o in book.orders
            for p in o.placements
            if exchange.forgotten & {p.venue_order_id, *p.venue_order_ids}
        }
        if error and not (named and named <= allowed):
            yield f"the page still says {error!r}"

    def _rounding(self, oid: str) -> Decimal:
        """The most an order's fills, as the book has them paid, may be out by
        the rounding alone. An average is out by half a place at most, so a
        total worked out from it by that on each share.

        - What the venue says of the whole is out on each share filled, and
          what its history was paid on each share of that. Once a fill of an
          order on no placement is taken back, what is left was paid is worked
          out from the average of all it had filled then (`_originated_busts`).
        - A fill is priced at the average where the book is then as near the
          venue's total as the two averages' rounding allows (`_price.py`): on
          each share before it and after it. Where what the fills before were
          paid is known, that is of the whole, so the widest counts; where it
          is not (a history, or one taken back so), of the fill alone, so each
          adds to those before.
        - And each price is rounded itself."""
        book, history = self.book, NONE
        order = self.exchange.true[oid]
        if not order.placement:
            history = sum((q for q, _ in order.prints[: order.history]), NONE)
        at, spans = history, [NONE]
        for each in book._standing():
            if each.venue_order_id == oid and as_decimal(each.quantity):
                before, at = at, at + as_decimal(each.quantity)
                spans.append(before + at)
        back = not order.placement and any(
            e.supersedes and e.venue_order_id == oid for e in book.executions
        )
        said = sum(spans, NONE) if history or back else max(spans)
        of = history + (order.highest if back else NONE)
        half = Decimal(5).scaleb(-self.exchange.places - 1)
        priced = Decimal(5).scaleb(-connectivity.PRICE_PLACES - 1)
        return half * (said + of + at) + priced * (at - history)

    def _differs(
        self,
        named: str,
        booked: tuple[Decimal, Decimal],
        stated: tuple[Decimal, Decimal],
        orders: list[str],
    ) -> Iterator[str]:
        if booked[0] != stated[0]:
            yield f"{named}: booked {booked[0]}, should be {stated[0]}"
        elif abs(booked[1] - stated[1]) > sum(map(self._rounding, orders), NONE):
            average, should = booked[1] / booked[0], stated[1] / stated[0]
            yield f"{named}: booked at {average:.4f}, should be {should:.4f}"


def held_to(seed: int, *lifted: str) -> tuple[list[str], Sequence]:
    sequence = Sequence(seed, *lifted)
    return asyncio.run(sequence.run()), sequence


@pytest.fixture
def quiet(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """No log, and a page that names all: how many it names is another's."""
    monkeypatch.setattr(_trader, "NAMED_MOST", 99)
    logging.getLogger("meridian.roles.connectivity").setLevel(logging.CRITICAL)
    yield
    logging.getLogger("meridian.roles.connectivity").setLevel(logging.NOTSET)


@pytest.mark.usefixtures("quiet")
@pytest.mark.parametrize("part", range(10))
def test_the_book_follows_the_venue_through_generated_sequences(part: int) -> None:
    for seed in range(SEED + part, SEED + SEQUENCES, 10):
        wrong, sequence = held_to(seed)
        assert not wrong, f"seed {seed}: {wrong}\n" + "\n".join(sequence.trace)


@pytest.mark.usefixtures("quiet")
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="known, not fixed")
@pytest.mark.parametrize("name", KNOWN)
def test_a_known_fault_shows_once_a_sequence_may_meet_it(name: str) -> None:
    known = KNOWN[name]
    wrong, sequence = held_to(known.seed, name)
    if wrong and not any(known.says in each for each in wrong):
        # Another fault than the one named: no expected failure.
        pytest.fail(f"{wrong}\n" + "\n".join(sequence.trace))
    assert not wrong, f"{known.what}: {wrong}"


@pytest.mark.usefixtures("quiet")
@pytest.mark.parametrize("name", FIXED)
def test_a_fault_fixed_shows_no_more_at_its_seed(name: str) -> None:
    wrong, sequence = held_to(FIXED[name].seed, name)
    assert not wrong, f"{FIXED[name].what}: {wrong}\n" + "\n".join(sequence.trace)
