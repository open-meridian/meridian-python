"""The venue of the generated sequences (`test_trader_sequences.py`), in memory:
what it lists, and what truly happened to each order."""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import timedelta
from decimal import Decimal
from typing import Any

from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import connectivity
from meridian.roles.connectivity import VenueOrder, VenueRefused, VenueUnanswered, testing
from orders_as_core import NONE
from test_connectivity_trader import FakeVenue
from trader_failures import VENUE_FAILS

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
        #: The time in force each order works at, which no listing states.
        self.tifs: dict[str, int] = {}
        #: Each replace asked of it: the placement, the limit, the time in force.
        self.changes: list[tuple[str, Decimal | None, int]] = []
        #: The request the Trader sends a replace for, and each sent so.
        self.asking = ""
        self.sent: set[str] = set()
        #: What the desk does while a start asks the venue something.
        self.at_start: Any = None
        #: Whether what is sent is still asked for, as the book has it: of a
        #: placement (no limit or time in force), or of a replace of it.
        self.asked_for: Any = lambda pid, *change: True
        #: Whether a replace still asked for names this limit and this time in
        #: force: one that names none leaves the order's own.
        self.retimed: Any = lambda pid, *change: True
        self.booked: Any = lambda oid: True
        #: What is done while the next replace is at the venue.
        self.meanwhile: Any = None
        #: How the next listing before a replace is late: "", the order as it
        #: stood before its last change, with its time or with none.
        self.late = ""
        #: The placements a late listing was given of: a change back it shows
        #: made already is not known taken.
        self.lated: set[str] = set()
        self.past: dict[str, list[VenueOrder]] = {}
        #: The cancels the `ems` asked for that the venue has not answered
        #: since, taken or refused, by placement.
        self.unanswered: dict[str, set[str]] = {}
        #: Whether the Trader was given a request: a refusal of the venue's
        #: answers no cancel it could not know of.
        self.known: Any = lambda crq: True
        #: Whether the desk still asks for a cancel of a placement.
        self.wanted: Any = lambda pid: True
        #: How many changes of each placement it refused.
        self.refusals: Counter[str] = Counter()
        #: Whether a cancel is refused while a replace of the order, its reply
        #: lost, is still being made: until the orders are next listed.
        self.one_at_a_time = False
        self.making: set[str] = set()

    def answers(self, pid: str, *, refused: bool = False) -> None:
        """It took the cancel of a placement's order, or refused it."""
        self.refusals[pid] += refused
        asked = self.unanswered.pop(pid, set())
        if refused and (unknown := {crq for crq in asked if not self.known(crq)}):
            self.unanswered[pid] = unknown

    async def _reply(self, call: str, works: Any, pid: str = "") -> Any:
        """The venue does what is asked, or not; its reply held, or lost."""
        if self.at_start is not None and call in ("accounts", "orders", "place"):
            self.at_start()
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
        if not self.asked_for(asked.placement_id):
            self.wrong.append(f"{asked.placement_id} sent, a change of it asked for before")

        def placed() -> Any:
            order, key = FakeVenue.place(self, code, asked)
            self.true[order.order_id] = Printed(asked.placement_id)
            self.tifs[order.order_id] = asked.time_in_force
            self.past[order.order_id] = [order]
            return order, key

        return await self._reply("place", placed, asked.placement_id)

    async def orders(self, code: str) -> Any:  # type: ignore[override]
        if self.unread:
            self.unread -= 1
            raise VenueUnanswered("timed out", "")
        return await self._reply("orders", self._listed)

    def _listed(self) -> tuple[list[VenueOrder], str]:
        self.making.clear()
        listed = [o for i, o in self.held.items() if i not in self.dropped]
        if not self.polled:
            how, self.late = self.late, ""
            return [self._behind(o, how) for o in listed], self.keep("orders", {})
        if not self.read:
            self.read = True
            for order in self.true.values():
                if not order.placement:
                    order.history, order.highest = len(order.prints), NONE
        for oid, order in self.true.items():
            order.filled_polls += oid in self.held and self.held[oid].status == "filled"
        self.seen = {o.order_id for o in self.held.values() if not self.works(o.order_id)}
        return listed, self.keep("orders", {})

    def _behind(self, order: VenueOrder, how: str) -> VenueOrder:
        """An order that works, as it stood before its last change. Where the
        book does not hold its fills the Trader could not know of one missed."""
        past = self.past.get(order.order_id, [])
        if not how or len(past) < 2 or not self.live(order.order_id):
            return order
        if not self.booked(order.order_id):
            return order
        self.lated.add(self.true[order.order_id].placement)
        before = past[-2]
        if before.status not in WORKS[:2]:
            return order
        return before if how == "timed" else replace(before, updated_at=None)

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
        if not self.wanted(pid):
            self.wrong.append(f"{pid}: a cancel sent that the desk no longer asks for")
        if not self.works(order_id) or order_id in self.making:
            self.answers(pid, refused=True)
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
            self.answers(pid, refused=True)
            raise
        self.answers(pid)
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
            self.refusals[self.true[order_id].placement] += 1
            raise VenueRefused("422", "Order is not open", "")
        held = self.held[order_id]
        left_out = self.quantity_left_out and not change.quantity_changed
        stated = None if self.replace_quantity == "none" or left_out else change.quantity
        self.stated.append((order_id, stated, order))
        pid, tif = self.true[order_id].placement, change.time_in_force
        if not self.asked_for(pid, change.limit, tif):
            self.wrong.append(f"{pid}: a replace sent that a later request took the place of")
        if tif != self.tifs[order_id] and not self.retimed(pid, change.limit, tif):
            self.wrong.append(f"{pid}: a time in force of {tif} sent that nobody asked for")
        self.changes.append((pid, change.limit, tif))
        self.sent.add(self.asking)
        done, self.meanwhile = self.meanwhile, None
        if done is not None:
            done(pid)
        if not self.new_orders and change.limit == held.limit:
            # Nothing a listing shows says whether it was taken.
            self.lost.add(pid) if self.fails.get("replace") else None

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
            self.past.setdefault(order_id, []).append(now)
            return now, ""

        try:
            return await self._reply("replace", changed, pid)
        except VenueRefused:
            self.refusals[pid] += 1
            raise
        except Exception:
            if self.one_at_a_time and self.works(order_id) and self.held[order_id] != held:
                self.making.add(order_id)
            raise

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
