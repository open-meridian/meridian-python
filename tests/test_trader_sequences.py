"""The connectivity `Trader` held to generated sequences: a venue, a book and
the client between them in memory, each step drawn from a fixed seed. Once the
faults stop and enough polls have passed, whatever the sequence was:

- the book holds, per order, what the venue says is filled, at its average;
- each order's end is reported once, and none before its fills;
- an acknowledgement and a replacement the venue made are in the book;
- under a trading stop no order the Trader placed still works at the venue;
- nothing was raised out of a delivery.

A sequence draws which steps and faults it uses, so few faults meet in one
and a failing one is short. `SEQUENCES=<n> SEED=<first>` runs others,
and a failure prints its seed and steps.

Kept out, since the Trader cannot tell them from the venue's cumulative
figures and the book as it reads it:

- a price corrected with the quantity unchanged (so nothing prints on an order
  after a fill is taken back until the book has followed);
- a fill taken back other than the last, which the Trader takes back first; one
  taken back from an order cancelled or let go, or from below what an accept
  moved;
- an order listed no more before the book names it, or before the book has its
  end and then a new process;
- a new process reading a book that lacks two facts or more, or one while the
  order changes (it fills further, or is cancelled), which it books again;
- a new process before the account's first read: an outside order passed over
  there, while a send is still to be said unknown, is history by its fill's
  time alone, and the Trader's clock stands still here;
- a person entering by hand a fill the book kept unplaced;
- an order done for the day, then a new process, which does not follow it: the
  book here keeps such a placement working;
- an order the venue rejects once a change of it was asked for, or a replace
  asked for while one is open: a rejection names no change, and the book takes
  it for the change's where one is open on an acknowledged placement, else
  the placement's
  (`test_trader_rules.py` holds both, failing as expected).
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

import grpc
import pytest

from meridian import CommandRefused, MeridianError
from meridian.client import REFUSAL_METADATA, _translated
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
    testing,
)
from meridian.roles.connectivity._telling import REFUSED_MOST
from meridian.roles.connectivity._trader import ENDED_POLLS
from meridian.suites import Recorder
from meridian.v1 import sidecar_pb2
from test_connectivity_trader import FakeVenue, Rig

SEQUENCES = int(os.environ.get("SEQUENCES", "10000"))
SEED = int(os.environ.get("SEED", "1"))
STEPS = 14
#: Polls enough, once nothing fails, for anything still owed to be settled.
QUIET = 8
#: The venue's figures are rounded to this many places, whichever is drawn.
PLACES = (2, 4, 8, 8)

STATUS = grpc.StatusCode
#: How a call to the book fails: recorded or not, and what the client raises.
#: The refusals are the wire's, through the client's own translation.
FAILURES: dict[str, tuple[bool, grpc.StatusCode, int, int]] = {
    "reply lost": (True, STATUS.DEADLINE_EXCEEDED, 0, 0),
    "recorded, then refused": (True, STATUS.RESOURCE_EXHAUSTED, 0, 0),
    "timed out": (False, STATUS.DEADLINE_EXCEEDED, 0, 0),
    "refused, no code": (False, STATUS.ABORTED, 0, 0),
    "overloaded": (
        False,
        STATUS.RESOURCE_EXHAUSTED,
        sidecar_pb2.REFUSAL_REASON_OVERLOADED,
        1,
    ),
    "database away": (
        False,
        STATUS.UNAVAILABLE,
        sidecar_pb2.REFUSAL_REASON_DATABASE_UNAVAILABLE,
        60,
    ),
    "claimed": (False, STATUS.ABORTED, sidecar_pb2.REFUSAL_REASON_CLAIMED, 0),
    "never": (False, STATUS.INVALID_ARGUMENT, 0, 0),
}
#: Those that say nothing of the act itself.
NO_ANSWER = sorted(set(FAILURES) - {"claimed", "never"})
#: How the venue fails a call: whether it took it, and what the adapter raises.
VENUE_FAILS: dict[str, tuple[bool, Any]] = {
    "refused": (False, lambda: VenueRefused("422", "refused", "")),
    "unanswered": (False, lambda: VenueUnanswered("timed out", "")),
    "taken, unanswered": (True, lambda: VenueUnanswered("timed out", "")),
    "raising": (False, lambda: RuntimeError("the adapter")),
    "taken, raising": (True, lambda: RuntimeError("the adapter")),
}
REPLACE = ops.PLACEMENT_CHANGE_KIND_REPLACE
WORKS = ("open", "partially_filled", "suspended", "done", "odd")


def raised(status: grpc.StatusCode, reason: int = 0, after: int = 0) -> Exception:
    said = sidecar_pb2.Refusal(reason=reason, retry_after_seconds=after)  # type: ignore[arg-type]
    beside = ((REFUSAL_METADATA, said.SerializeToString()),) if reason else ()
    failed = grpc.aio.AioRpcError(
        status, grpc.aio.Metadata(), grpc.aio.Metadata(*beside), "the book"
    )
    try:
        _translated("the act", failed, "key")
    except Exception as said_so:
        return said_so
    raise AssertionError("the client raised nothing")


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

    def total(self, first: int = 0) -> tuple[Decimal, Decimal]:
        prints = self.prints[first:]
        return (
            sum((q for q, _ in prints), Decimal(0)),
            sum((q * p for q, p in prints), Decimal(0)),
        )


class Exchange(FakeVenue):
    """The venue: `held` is what it lists, `true` what happened."""

    statuses = {
        **FakeVenue.statuses,
        "expired": connectivity.EXPIRED,
        "replaced": connectivity.REPLACED,
        "suspended": connectivity.SUSPENDED,
        "done": connectivity.DONE_FOR_DAY,
    }

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.true: dict[str, Printed] = {}
        self.dropped: dict[str, VenueOrder] = {}
        self.tick = 0
        self.unread = 0
        self.read = False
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
        self.past: dict[str, list[VenueOrder]] = {}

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

    def _sends(self, what: str) -> None:
        if self.stopped:
            self.wrong.append(f"{what} sent under a stop")

    def at(self) -> Any:
        self.tick += 1
        return testing.NOW + timedelta(seconds=self.tick)

    async def place(self, code: str, asked: Any) -> Any:  # type: ignore[override]
        self._sends(asked.placement_id)

        def placed() -> Any:
            order, key = FakeVenue.place(self, code, asked)
            self.true[order.order_id] = Printed(asked.placement_id)
            return order, key

        return await self._reply("place", placed, asked.placement_id)

    async def orders(self, code: str) -> Any:  # type: ignore[override]
        if self.unread:
            self.unread -= 1
            raise VenueUnanswered("timed out", "")
        return await self._reply("orders", self._listed)

    def _listed(self) -> tuple[list[VenueOrder], str]:
        if not self.read:
            self.read = True
            for order in self.true.values():
                order.history = 0 if order.placement else len(order.prints)
        for oid, order in self.true.items():
            order.filled_polls += oid in self.held and self.held[oid].status == "filled"
        self.seen = {o.order_id for o in self.held.values() if not self.works(o.order_id)}
        listed = [o for i, o in self.held.items() if i not in self.dropped]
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

    async def cancel(self, code: str, order_id: str) -> Any:  # type: ignore[override]
        self.asked.append(("cancel", order_id))
        if not self.works(order_id):
            raise VenueRefused("422", "Order is not open", "")

        def cancelled() -> str:
            if self.slow:
                self.cancelling.append(order_id)
            else:
                self.state(order_id, status="canceled")
            return ""

        return await self._reply("cancel", cancelled)

    def replaced(self, oid: str) -> str:
        """The order replaced by a new one for what is left of it."""
        now = str(len(self.held) + 1)
        held, at = self.held[oid], self.at()
        left = (held.quantity or Decimal(0)) - held.filled
        self.true[now] = Printed(self.true[oid].placement)
        self.held[now] = VenueOrder(now, "", "open", symbol="AAPL", side="buy", replaces=oid,
                                    quantity=left, placed_at=at, updated_at=at)  # fmt: skip
        self.held[oid] = replace(held, status="replaced", replaced_by=now, updated_at=at)
        return now

    async def replace(self, code: str, order: Any, order_id: str, change: Any) -> Any:  # type: ignore[override]
        self._sends(f"a replace of {order_id}")
        if not self.live(order_id):
            raise VenueRefused("422", "Order is not open", "")

        def changed() -> Any:
            if self.new_orders:
                return self.held[self.replaced(order_id)], ""
            now = replace(self.held[order_id], limit=change.limit, updated_at=self.at())
            self.held[order_id] = now
            return now, ""

        return await self._reply("replace", changed, self.true[order_id].placement)

    def live(self, oid: str) -> bool:
        return self.held[oid].status in WORKS[:2] and oid not in self.dropped

    def works(self, oid: str) -> bool:
        """Whether it works at the venue, suspended or not."""
        return self.held[oid].status in WORKS and oid not in self.dropped


ENDS = {
    ops.PLACEMENT_EVENT_CANCELLED: ops.PLACEMENT_STATE_CANCELLED,
    ops.PLACEMENT_EVENT_EXPIRED: ops.PLACEMENT_STATE_EXPIRED,
    ops.PLACEMENT_EVENT_REJECTED: ops.PLACEMENT_STATE_REJECTED,
}


class Book(Rig):
    """The book of record as core keeps it: each fact checked by its key, a
    placement moved by its events, a read that may be behind, and each call
    failing as `failing` says next."""

    def __init__(self, recorder: Recorder, exchange: Exchange) -> None:
        super().__init__(recorder, broker=exchange, sent=Sent(None))
        self.exchange = exchange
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
        #: What each placement was refused for good, and how often a fill was.
        self.refused: dict[str, set[str]] = {}
        self.fills_refused: Counter[str] = Counter()
        #: The changes asked for on each placement and not settled.
        self.pending: dict[str, list[str]] = {}
        self.unknown: set[str] = set()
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
        if how in ("claimed", "never"):
            if row == "ReportExecution":
                self.fills_refused[named] += 1
            else:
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
        return answered

    def _read(self, asked: Any) -> Any:
        # Never behind what it has shown this process.
        whole = self.executions
        self.reached = max(self.reached, len(whole) - self.behind)
        self.executions = whole[: self.reached]
        try:
            listed = self._listed(asked)
            listed.watermark.partitions[0].sequence = len(self.executions)
            return listed
        finally:
            self.executions = whole

    def _dated(self, asked: Any) -> Any:
        if self.undated:
            self.undated -= 1
            return ops.ComputeDateResult(outcome=ops.DATE_OUTCOME_CALENDAR_NOT_HELD)
        return testing.settled()

    def of(self, pid: str) -> ops.Placement:
        return next(p for o in self.orders for p in o.placements if p.placement_id == pid)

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
        held, event = self.of(asked.placement_id), asked.event
        pid, state, pending = held.placement_id, held.status.state, self.pending
        if asked.venue_order_id:
            held.venue_order_id = asked.venue_order_id
            if asked.venue_order_id not in held.venue_order_ids:
                held.venue_order_ids.append(asked.venue_order_id)
        if event == ops.PLACEMENT_EVENT_REJECTED and (
            state == ops.PLACEMENT_STATE_WORKING and pending.get(pid)
        ):
            # The venue refusing the change last asked for.
            pending[pid].pop()
            for request in reversed(held.change_requests):
                if request.outcome == ops.CHANGE_REQUEST_OUTCOME_PENDING:
                    request.outcome = ops.CHANGE_REQUEST_OUTCOME_REJECTED
                    break
        elif event == ops.PLACEMENT_EVENT_REJECTED and state == ops.PLACEMENT_STATE_FILLED:
            pass  # An accept's: only a live placement ends rejected.
        elif event in ENDS:
            self.ends[pid] += 1
            short = self.stands(placement=pid)[0] != self.stated(pid)[0]
            if short and self.fills_refused[pid] < REFUSED_MOST:
                self.wrong.append(f"{pid}: its end before its fills")
            held.status.state = ENDS[event]
            pending.pop(pid, None)
            self.unknown.discard(pid)
            for request in held.change_requests:
                request.outcome = ops.CHANGE_REQUEST_OUTCOME_APPLIED
        elif event == ops.PLACEMENT_EVENT_ACKNOWLEDGED:
            if state == ops.PLACEMENT_STATE_QUEUED:
                held.status.state = ops.PLACEMENT_STATE_WORKING
        elif event == ops.PLACEMENT_EVENT_REPLACED:
            pending[pid] = [k for k in pending.get(pid, []) if k != "replace"]
            for request in held.change_requests:
                if request.placement_change.kind == ops.PLACEMENT_CHANGE_KIND_REPLACE:
                    request.outcome = ops.CHANGE_REQUEST_OUTCOME_APPLIED
        elif event == ops.PLACEMENT_EVENT_RESTATED:
            if asked.HasField("quantity"):
                held.quantity.CopyFrom(asked.quantity)
        elif event == ops.PLACEMENT_EVENT_OUTCOME_UNKNOWN:
            self.unknown.add(pid)
            del held.status.conditions[:]
            held.status.conditions.add(
                condition=ops.PLACEMENT_CONDITION_OUTCOME_UNKNOWN,
                unknown_reason=asked.unknown_reason,
                status_as_reported=asked.status_as_reported,
            )
        elif event == ops.PLACEMENT_EVENT_OUTCOME_RESOLVED:
            self.unknown.discard(pid)
            del held.status.conditions[:]
        return ops.ReportPlacementResult(placement=held)

    def _requested(self, asked: Any) -> Any:
        if self.unmapped:
            raise raised(STATUS.PERMISSION_DENIED)

        def opened() -> Any:
            pid = asked.placement_id
            if self.ends[pid]:
                self.wrong.append(f"{pid}: a stop's request after its end")
            self.pending.setdefault(pid, []).append("cancel")
            self.of(pid).change_requests.add(outcome=ops.CHANGE_REQUEST_OUTCOME_PENDING)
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


class Sequence:
    """One sequence, from its seed."""

    def __init__(self, seed: int) -> None:
        self.draw = random.Random(seed)
        self.trace: list[str] = []
        self.exchange = Exchange(Rig.code)
        self.book = Book(Recorder("broker"), self.exchange)
        self.uses = {u for u in STEPS_OF if self.draw.random() < 0.2}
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
        self.stopped = False
        self.requests = 0
        self.accepted = 0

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
        pid = f"PLC-01JAE0000000000000000000{len(self.book.orders) + 1}"
        held = self.book.placement(pid)
        self.book.orders.append(testing.order_of(held))
        await self.hear(self.book.of(pid))
        return pid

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
            and not (kind == REPLACE and "replace" in self.book.pending.get(p.placement_id, []))
        ]  # fmt: skip
        if not ready:
            return False
        held = self.draw.choice(ready)
        self.requests += 1
        asked = testing.asking(held, kind, f"CRQ-{self.requests}", **change)
        held.CopyFrom(asked)
        cancel = kind == ops.PLACEMENT_CHANGE_KIND_CANCEL
        self.book.pending.setdefault(held.placement_id, []).append(
            "cancel" if cancel else "replace"
        )
        await self.hear(held)
        return held.placement_id[-1]

    async def cancel(self) -> Any:
        return await self._ask(ops.PLACEMENT_CHANGE_KIND_CANCEL)

    async def replace(self) -> Any:
        limit = testing.money("231")
        return await self._ask(ops.PLACEMENT_CHANGE_KIND_REPLACE, limit_price=limit)

    async def venue_replaces(self) -> Any:
        ready = [
            o for o in self.orders() if self.exchange.true[o].placement.startswith("PLC-01")
        ]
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
                pid, state=ops.PLACEMENT_STATE_FILLED, venue_order_id=oid
            )
            self.book.orders.append(testing.order_of(held))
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

    async def cancels_fail(self) -> Any:
        return self._venue_fails("cancel", 3)

    async def replaces_fail(self) -> Any:
        return self._venue_fails("replace")

    def _venue_fails(self, call: str, most: int = 1) -> str:
        how, times = self.draw.choice(sorted(VENUE_FAILS)), self.draw.randint(1, most)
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
        # A placement the book never had acknowledged ends by a refusal.
        never = pid and self.book.of(pid).status.state == ops.PLACEMENT_STATE_QUEUED
        if never or self.draw.random() < 0.5:
            self.exchange.state(oid, status="canceled")
            return f"{oid} cancelled"
        await self._stream("order_cancel_rejected", self.exchange.held[oid], None)
        return f"{oid} refused"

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
            and self.book.instructed == 2
            and not self.book.of(self.exchange.true[o].placement).change_requests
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
            or any(self.book.pending.values())
        )
        if self.book.outage or not self.exchange.read:
            return False
        self.book.behind = min(self.book.behind, 1) if same and clear else 0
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
        self.trace.append("the faults stop")
        book.outage = False
        self.exchange.fails.clear()
        self.exchange.slow = False
        for oid in self.exchange.cancelling:
            if self.exchange.works(oid):
                self.exchange.state(oid, status="canceled")
        for oid in self.exchange.true:
            if self.exchange.held[oid].status == "odd":
                filled = self.exchange.held[oid].filled
                self.exchange.state(oid, status="partially_filled" if filled else "open")
        book.failing.clear()
        book.away.clear()
        book.behind = book.undated = 0
        book.unmapped = False
        for _ in range(QUIET):
            await self.poll()
        return [*self.found(), *book.wrong, *self.exchange.wrong]

    def found(self) -> Iterator[str]:
        book, exchange, error = self.book, self.exchange, self.book.trader.shown.error
        dropped = False
        for held in [p for o in book.orders for p in o.placements]:
            pid = held.placement_id
            if not pid.startswith("PLC-01"):
                works = exchange.works(held.venue_order_id)
                if self.stopped and works and pid not in error:
                    yield f"{pid}: still works at the venue under a stop"
                continue
            lost = book.refused.get(pid, set())
            over = book.ends[pid] > 0
            mine = [o for o, t in exchange.true.items() if t.placement == pid]
            if not mine:
                queued = held.status.state == ops.PLACEMENT_STATE_QUEUED
                if queued and pid not in book.unknown and not self.stopped and not lost:
                    yield f"{pid}: neither sent, nor said rejected or unknown"
                dropped |= queued and bool(lost)
                continue
            yield from self._differs(pid, book.stands(placement=pid), book.stated(pid))
            last = exchange.held[mine[-1]]
            named = pid in error
            dropped |= bool(lost)
            refused = last.status == "rejected" and not last.filled
            told = refused or (lost and (named or over))
            if held.venue_order_id != last.order_id and not told:
                yield f"{pid}: the book has order {held.venue_order_id!r}, not {last.order_id}"
            ended = int(last.status in ("canceled", "expired", "rejected"))
            if book.ends[pid] != ended and not (lost and named):
                yield f"{pid}: its end reported {book.ends[pid]} times, should be {ended}"
            if pid in book.unknown and not (lost and (named or over)):
                yield f"{pid}: still said unknown"
            if self.stopped and exchange.works(last.order_id) and not named:
                yield f"{pid}: still works at the venue under a stop"
            if ended and over and book.pending.get(pid):
                yield f"{pid}: a change left open on an ended placement"
            if held.status.state in ENDS.values() and not ended:
                yield f"{pid}: ended in the book and not at the venue"
        for oid, order in exchange.true.items():
            if not order.placement:
                yield from self._differs(
                    f"order {oid}", book.stands(order=oid), order.total(order.history)
                )
        for each in book.executions:
            # Two fills at 200 are an outside order's first.
            if not each.supersedes and not 199 <= as_decimal(each.price.amount) <= 233:
                yield f"a fill booked at {as_decimal(each.price.amount)}"
        # A replace taken is told once its order works again.
        stands = {t.placement for o, t in exchange.true.items()
                  if exchange.works(o) and not exchange.live(o)}  # fmt: skip
        named = set(re.findall(r"PLC-\w+", error))
        if error and not dropped and not named <= exchange.lost | stands:
            yield f"the page still says {error!r}"

    def _differs(
        self, named: str, booked: tuple[Decimal, Decimal], stated: tuple[Decimal, Decimal]
    ) -> Iterator[str]:
        # The venue's total is out by half a place on each of 20 at most, and a
        # price is its average where the two averages' rounding allows it, half
        # a place on each of 20 before the fill and after it.
        rounded = max(Decimal(30).scaleb(-self.exchange.places), Decimal("0.001"))
        if booked[0] != stated[0]:
            yield f"{named}: booked {booked[0]}, should be {stated[0]}"
        elif abs(booked[1] - stated[1]) > rounded:
            average, should = booked[1] / booked[0], stated[1] / stated[0]
            yield f"{named}: booked at {average:.4f}, should be {should:.4f}"


def held_to(seed: int) -> tuple[list[str], Sequence]:
    sequence = Sequence(seed)
    return asyncio.run(sequence.run()), sequence


@pytest.mark.parametrize("part", range(10))
def test_the_book_follows_the_venue_through_generated_sequences(part: int) -> None:
    logging.getLogger("meridian.roles.connectivity").setLevel(logging.CRITICAL)
    try:
        for seed in range(SEED + part, SEED + SEQUENCES, 10):
            wrong, sequence = held_to(seed)
            assert not wrong, f"seed {seed}: {wrong}\n" + "\n".join(sequence.trace)
    finally:
        logging.getLogger("meridian.roles.connectivity").setLevel(logging.NOTSET)
