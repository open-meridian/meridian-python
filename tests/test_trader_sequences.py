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
  order fills further, which it books again;
- a person entering by hand a fill the book kept unplaced.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import random
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import timedelta
from decimal import Decimal
from typing import Any

import grpc
import pytest

from meridian import CommandRefused, MeridianError
from meridian.client import REFUSAL_METADATA, _translated
from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import connectivity
from meridian.roles.connectivity import (
    Originated,
    VenueOrder,
    VenueRefused,
    VenueUnanswered,
    testing,
)
from meridian.roles.connectivity._trader import ENDED_POLLS
from meridian.suites import Recorder
from meridian.v1 import sidecar_pb2
from test_connectivity_trader import FakeVenue, Rig

SEQUENCES = int(os.environ.get("SEQUENCES", "20000"))
SEED = int(os.environ.get("SEED", "1"))
STEPS = 14
#: Polls enough, once nothing fails, for anything still owed to be settled.
QUIET = 6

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
}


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

    def at(self) -> Any:
        self.tick += 1
        return testing.NOW + timedelta(seconds=self.tick)

    def place(self, code: str, asked: Any) -> tuple[VenueOrder, str]:
        order, key = super().place(code, asked)
        self.true[order.order_id] = Printed(asked.placement_id)
        return order, key

    def orders(self, code: str) -> tuple[list[VenueOrder], str]:
        if self.unread:
            self.unread -= 1
            raise VenueUnanswered("timed out", "")
        if not self.read:
            self.read = True
            for order in self.true.values():
                order.history = 0 if order.placement else len(order.prints)
        for oid, order in self.true.items():
            order.filled_polls += oid in self.held and self.held[oid].status == "filled"
        self.seen = {o.order_id for o in self.held.values() if not self.live(o.order_id)}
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
            average=round(paid / filled, 8) if filled else None,
            last_fill=self.true[oid].prints[-1] if last else None,
            status=status,
            filled_at=at,
            updated_at=at,
        )

    def cancel(self, code: str, order_id: str) -> str:
        if not self.live(order_id):
            self.asked.append(("cancel", order_id))
            raise VenueRefused("422", "Order is not open", "")
        key = super().cancel(code, order_id)
        self.held[order_id] = replace(self.held[order_id], updated_at=self.at())
        return key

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

    def replace(self, code: str, order: Any, order_id: str, change: Any) -> Any:
        if not self.live(order_id):
            self.asked.append(("replace", order_id))
            raise VenueRefused("422", "Order is not open", "")
        if not self.new_orders:
            return super().replace(code, order, order_id, change)
        self.asked.append(("replace", order_id))
        return self.held[self.replaced(order_id)], self.keep("replaced", {})

    def live(self, oid: str) -> bool:
        return self.held[oid].status in ("open", "partially_filled") and oid not in self.dropped


class Book(Rig):
    """The book of record as core keeps it: each fact checked by its key, a
    placement moved by its events, a read that may be behind, and each call
    failing as `failing` says next."""

    def __init__(self, recorder: Recorder, exchange: Exchange) -> None:
        super().__init__(recorder, broker=exchange)
        self.exchange = exchange
        self.failing: dict[str, list[str]] = {}
        self.away: dict[str, str] = {}
        self.keys: dict[str, tuple[bytes, Any]] = {}
        self.behind = self.reached = 0
        self.unmapped = False
        self.wrong: list[str] = []
        self.ends: Counter[str] = Counter()
        self.undated = 0
        for row, works in (
            ("ReportExecution", self._fact),
            ("ReportPlacement", self._event),
            ("RequestPlacementChange", self._requested),
            ("ListOrders", self._read),
            ("ComputeDate", self._dated),
        ):
            recorder.answer(
                row, lambda asked, row=row, works=works: self._call(row, works, asked)
            )

    def _call(self, row: str, works: Any, asked: Any) -> Any:
        named = getattr(asked, "placement_id", "") or getattr(asked, "venue_order_id", "")
        waiting = self.failing.get(row)
        away = self.away.get(named, "") if row == "ReportExecution" else ""
        how = waiting.pop(0) if waiting else away
        if not how:
            return works(asked)
        recorded, status, reason, after = FAILURES[how]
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

    def _event(self, asked: Any) -> Any:
        return self._keyed(asked, lambda: self._moved(asked))

    def _moved(self, asked: Any) -> Any:
        held, event = self.of(asked.placement_id), asked.event
        if event in (ops.PLACEMENT_EVENT_CANCELLED, ops.PLACEMENT_EVENT_EXPIRED):
            self.ends[held.placement_id] += 1
            if self.stands(placement=held.placement_id)[0] != self.stated(held.placement_id)[0]:
                self.wrong.append(f"{held.placement_id}: its end before its fills")
            held.status.state = ops.PLACEMENT_STATE_CANCELLED
        elif event in (ops.PLACEMENT_EVENT_ACKNOWLEDGED, ops.PLACEMENT_EVENT_REPLACED,
                       ops.PLACEMENT_EVENT_RESTATED):  # fmt: skip
            held.venue_order_id = asked.venue_order_id
            if asked.venue_order_id not in held.venue_order_ids:
                held.venue_order_ids.append(asked.venue_order_id)
            held.status.state = ops.PLACEMENT_STATE_WORKING
            for request in held.change_requests:
                if event == ops.PLACEMENT_EVENT_REPLACED:
                    request.outcome = ops.CHANGE_REQUEST_OUTCOME_APPLIED
        return ops.ReportPlacementResult(placement=held)

    def _requested(self, asked: Any) -> Any:
        return self._keyed(asked, lambda: ops.RequestPlacementChangeResult())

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
    "stop": ("stop",),
    "restart": ("restart",),
    "drop": ("drop",),
    "facts fail": ("fact fails", "facts away"),
    "events fail": ("event fails",),
    "reads fail": ("read fails",),
    "behind": ("behind",),
    "undated": ("undated",),
    "unmapped": ("unmapped",),
    "first read fails": (),
}
#: What is nothing without another.
NEEDS = {"accept": "outside", "drop": "cancel", "first read fails": "outside"}


class Sequence:
    """One sequence, from its seed."""

    def __init__(self, seed: int) -> None:
        self.draw = random.Random(seed)
        self.trace: list[str] = []
        self.exchange = Exchange(Rig.code)
        self.book = Book(Recorder("broker"), self.exchange)
        self.uses = {u for u in STEPS_OF if self.draw.random() < 0.3}
        self.uses |= {NEEDS[u] for u in self.uses if u in NEEDS}
        self.steps = ["fill", "fill", "poll", "poll"]
        self.steps += [s for u in STEPS_OF if u in self.uses for s in STEPS_OF[u]]
        self.exchange.new_orders = self.draw.random() < 0.7
        self.exchange.unread = int("first read fails" in self.uses)
        self.last_stated = self.draw.random() < 0.5
        self.stopped = False
        self.requests = 0
        self.accepted = 0

    # ── The steps ──

    def orders(self, **wanted: bool) -> list[str]:
        return [o for o in self.exchange.true if self.exchange.live(o)]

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
            and self.exchange.live(p.venue_order_id)
        ]  # fmt: skip
        if not ready:
            return False
        held = self.draw.choice(ready)
        self.requests += 1
        asked = testing.asking(held, kind, f"CRQ-{self.requests}", **change)
        held.CopyFrom(asked)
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
            if self.draw.random() < 0.8:
                await self.hear(held)
            return f"{oid}: {len(fills)} fills on {pid}"
        return False

    async def stop(self) -> Any:
        if self.stopped:
            return False
        self.stopped = True
        try:
            await self.book.instruct(ops.TRADING_INSTRUCTION_VALUE_STOP)
        except MeridianError as failed:
            self.book.wrong.append(f"raised out of a delivery: {failed}")
        return None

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
        )
        self.book.behind = min(self.book.behind, 1) if same and clear else 0
        self.book.restarted()
        if self.stopped:
            held = ops.TradingInstruction(
                target=ops.TradingInstructionTarget(instance_id=self.book.instance),
                value=ops.TRADING_INSTRUCTION_VALUE_STOP,
                entry=ops.EntryMeta(entry_id="ENT-stop-1"),
            )
            self.book.recorder.answer(
                "ListTradingInstructions",
                lambda _: ops.ListTradingInstructionsResult(instructions=[held]),
            )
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
        how = self.draw.choice(sorted(FAILURES))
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
        book.failing.clear()
        book.away.clear()
        book.behind = book.undated = 0
        book.unmapped = False
        for _ in range(QUIET):
            await self.poll()
        return [*self.found(), *book.wrong]

    def found(self) -> Iterator[str]:
        book, exchange = self.book, self.exchange
        for held in [p for o in book.orders for p in o.placements]:
            pid = held.placement_id
            if not pid.startswith("PLC-01"):
                continue
            mine = [o for o, t in exchange.true.items() if t.placement == pid]
            if not mine:
                if not self.stopped:
                    yield f"{pid}: never sent"
                continue
            yield from self._differs(pid, book.stands(placement=pid), book.stated(pid))
            last = exchange.held[mine[-1]]
            if held.venue_order_id != last.order_id:
                yield f"{pid}: the book has order {held.venue_order_id!r}, not {last.order_id}"
            ended = int(last.status in ("canceled", "expired"))
            if book.ends[pid] != ended:
                yield f"{pid}: its end reported {book.ends[pid]} times, should be {ended}"
            if self.stopped and exchange.live(last.order_id):
                yield f"{pid}: still works at the venue under a stop"
        for oid, order in exchange.true.items():
            if not order.placement:
                yield from self._differs(
                    f"order {oid}", book.stands(order=oid), order.total(order.history)
                )
        if book.trader.shown.error:
            yield f"the page still says {book.trader.shown.error!r}"

    @staticmethod
    def _differs(
        named: str, booked: tuple[Decimal, Decimal], stated: tuple[Decimal, Decimal]
    ) -> Iterator[str]:
        if booked[0] != stated[0]:
            yield f"{named}: booked {booked[0]}, should be {stated[0]}"
        elif abs(booked[1] - stated[1]) > Decimal("0.001"):
            average, should = booked[1] / booked[0], stated[1] / stated[0]
            yield f"{named}: booked at {average:.2f}, should be {should:.2f}"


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
