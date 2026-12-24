"""What a replace asks the broker for: the figure sent is of the venue's present
order, the one reported to the book is the placement's, and where what the
venue counts is not known nothing is sent.

The venue is the sequences' (`Exchange`), and the book its copy of core's."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles.connectivity import testing
from meridian.roles.connectivity._telling import REFUSED_MOST
from meridian.suites import Recorder
from test_connectivity_trader import Rig
from trader_book import REPLACE, Book
from trader_exchange import Exchange

PLC = "PLC-01JAE00000000000000000001"
REJECTED = ops.PLACEMENT_EVENT_REJECTED
REPLACED = ops.PLACEMENT_EVENT_REPLACED
RESTATED = ops.PLACEMENT_EVENT_RESTATED
UNSUPPORTED = ops.REJECTION_REASON_UNSUPPORTED
DAY = ops.TIME_IN_FORCE_DAY
GTC = ops.TIME_IN_FORCE_GOOD_TILL_CANCELLED


class Desk:
    """An order for 10 at a venue that declares `declared` of its replaces."""

    def __init__(self, declared: str = "", *, counts: str = "total", left_out: bool = False,
                 new_orders: bool = True) -> None:  # fmt: skip
        self.venue = Exchange(Rig.code)
        self.venue.counts, self.venue.new_orders = counts, new_orders
        self.venue.replace_quantity = declared
        self.venue.quantity_left_out = left_out
        self.book = Book(Recorder("broker"), self.venue)
        self.requests = 0

    async def places(self) -> None:
        await self.book.trader.start()
        held = self.book.placement(PLC)
        order = testing.order_of(held)
        del order.placements[:]
        self.book.orders.append(order)
        await self.book.hear(self.book.placement_opened(order, held))

    async def fills(self, oid: str, quantity: int, *, read: bool = True) -> None:
        self.venue.true[oid].prints.append((Decimal(quantity), Decimal(230)))
        self.venue.state(oid)
        if read:
            await self.poll()

    async def poll(self, times: int = 1) -> None:
        for _ in range(times):
            await self.book.trader.poll()

    def asks(self, **change: Any) -> ops.Placement:
        """A replace the `ems` asks for, in the book and not yet heard."""
        self.requests += 1
        held = self.book.of(PLC)
        held.CopyFrom(testing.asking(held, REPLACE, f"CRQ-{self.requests}", **change))
        heard = ops.Placement()
        heard.CopyFrom(held)
        return heard

    async def replaces(self, limit: str = "231", quantity: str = "") -> None:
        change: dict[str, Any] = {"limit_price": testing.money(limit)} if limit else {}
        if quantity:
            change["quantity"] = testing.decimal(quantity)
        await self.book.hear(self.asks(**change))

    async def retimes(self, tif: Any) -> None:
        """A replace of the time in force alone."""
        await self.book.hear(self.asks(time_in_force=tif))

    async def restarts(self) -> None:
        """Another process: it reads the book, then runs."""
        self.book.restarted()
        await self.book.trader.start()
        self.book.trader.started.set()

    @property
    def sent(self) -> list[tuple[str, Decimal | None]]:
        return [(oid, quantity) for oid, quantity, _ in self.venue.stated]

    def told(self, event: int) -> list[Any]:
        return [e for e in self.book.recorder.on("ReportPlacement") if e.event == event]

    def quantities(self, event: int = REPLACED) -> list[Decimal]:
        return [as_decimal(e.quantity) for e in self.told(event)]

    def why(self) -> str:
        """Why the last replace refused was, as kept in its raw record."""
        (said,) = self.told(REJECTED)
        assert said.rejection_reason == UNSUPPORTED
        return str(self.venue.kept[-1][1]["why"])

    def most(self) -> Decimal:
        """All the venue could fill of the placement."""
        filled = self.book.stated(PLC)[0]
        return filled + sum((self.venue.left(o) for o in self.venue.on(PLC)), Decimal(0))


async def _successor(desk: Desk, fills: int = 2) -> None:
    """10 ordered; the first order fills 4 and is replaced by one for 6, which
    fills `fills`."""
    await desk.places()
    await desk.fills("1", 4)
    desk.venue.replaced("1")
    await desk.poll()
    if fills:
        await desk.fills("2", fills)


def run(work: Any) -> None:
    asyncio.run(asyncio.wait_for(work, 10))


# ── The figure ────────────────────────────────────────────────────────────


def test_a_limit_only_replace_of_a_successor_asks_for_its_own_quantity() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await _successor(desk)
        await desk.replaces()

    run(steps())
    assert desk.sent == [("2", Decimal(6))] and desk.quantities() == [Decimal(10)]
    assert desk.most() == 10


def test_what_is_sent_and_what_is_reported_are_two_figures() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await _successor(desk)
        await desk.replaces(quantity="12")

    run(steps())
    assert desk.sent == [("2", Decimal(8))] and desk.quantities() == [Decimal(12)]
    assert desk.most() == 12


@pytest.mark.parametrize("counts", ["total", "leaves"])
def test_an_adapter_that_declares_nothing_is_refused_once_its_order_has_filled(
    counts: str,
) -> None:
    desk = Desk(counts=counts)

    async def steps() -> None:
        await desk.places()
        await desk.replaces("231")
        assert desk.sent == [("1", Decimal(10))], "nothing filled: its own quantity"
        await desk.fills("2", 3)
        await desk.replaces("232")

    run(steps())
    assert desk.sent == [("1", Decimal(10))] and desk.most() == 10
    assert "replace_quantity" in desk.why()


@pytest.mark.parametrize("quantity", ["", "12"])
def test_an_unanswered_replace_taken_in_place_on_a_successor_is_reported(
    quantity: str,
) -> None:
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await _successor(desk)
        desk.venue.fails["replace"] = ["taken, unanswered"]
        await desk.replaces(quantity=quantity)
        assert not desk.quantities()
        await desk.poll()

    run(steps())
    assert desk.sent == [("2", Decimal(8 if quantity else 6))]
    assert desk.quantities() == [Decimal(quantity or 10)]
    assert not desk.book.trader.shown.error
    assert desk.most() == Decimal(quantity or 10)


def test_a_replace_heard_with_no_listing_waits_for_the_order_to_be_read() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await _successor(desk)
        desk.asks(limit_price=testing.money("231"))
        desk.venue.unread = 1
        await desk.restarts()
        await desk.poll()
        assert not desk.sent
        await desk.poll()
        assert PLC not in desk.book.trader.shown.error

    run(steps())
    assert desk.sent == [("2", Decimal(6))] and desk.quantities() == [Decimal(10)]
    assert not desk.told(REJECTED)


# ── What is refused, and what is not ──────────────────────────────────────


@pytest.mark.parametrize(
    ("declared", "counts", "left_out", "quantity", "says"),
    [
        ("leaves", "leaves", False, "", "what is left"),
        ("total", "total", False, "6", "has filled"),
        ("total", "total", False, "5", "has filled"),
        ("none", "total", False, "12", "takes no quantity"),
        ("whole", "total", False, "", "replace_quantity"),
        ("", "total", True, "12", "replace_quantity"),
    ],
    ids=["leaves", "to what has filled", "to less", "none", "no such word", "undeclared"],
)
def test_a_replace_no_figure_is_right_for_is_refused_and_nothing_sent(
    declared: str, counts: str, left_out: bool, quantity: str, says: str
) -> None:
    desk = Desk(declared, counts=counts, left_out=left_out)

    async def steps() -> None:
        await _successor(desk)
        await desk.replaces(quantity=quantity)

    run(steps())
    assert not desk.sent and desk.most() == 10
    assert says in desk.why() and desk.book.placement_open(PLC) == 4


@pytest.mark.parametrize(("declared", "left_out"), [("none", False), ("", True)])
def test_a_limit_only_replace_that_states_no_quantity_is_sent(
    declared: str, left_out: bool
) -> None:
    desk = Desk(declared, left_out=left_out)

    async def steps() -> None:
        await _successor(desk)
        await desk.replaces()

    run(steps())
    assert desk.sent == [("2", None)] and desk.quantities() == [Decimal(10)]
    assert desk.most() == 10 and desk.venue.held["3"].limit == Decimal(231)


def test_an_undeclared_adapter_is_refused_on_the_successor_of_an_order_that_filled() -> None:
    """A venue may count the whole chain's fills, as FIX's OrderQty does: the
    successor's own 6 would then leave 2 working."""
    desk = Desk()

    async def steps() -> None:
        await _successor(desk, fills=0)
        await desk.replaces()

    run(steps())
    assert not desk.sent and "replace_quantity" in desk.why()


@pytest.mark.parametrize("declared", ["", "leaves"])
def test_a_fill_since_the_last_poll_is_read_before_an_order_it_matters_to_is_replaced(
    declared: str,
) -> None:
    desk = Desk(declared, counts="leaves")

    async def steps() -> None:
        await desk.places()
        await desk.fills("1", 4, read=False)
        await desk.replaces()

    run(steps())
    assert not desk.sent and desk.why() and desk.most() == 10


def test_the_adapter_is_given_the_order_as_it_was_listed() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await _successor(desk)
        await desk.replaces()

    run(steps())
    ((_, _, listed),) = desk.venue.stated
    assert listed is not None
    assert (listed.order_id, listed.quantity, listed.filled) == ("2", Decimal(6), Decimal(2))


# ── One at a time, each once ──────────────────────────────────────────────


def test_a_second_replace_waits_until_the_first_is_answered() -> None:
    """The book closes both with the first's report, as core does: the second
    is not sent, and is named."""
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.fails["replace"] = ["taken, unanswered"]
        await desk.replaces("231")
        await desk.replaces("232")
        assert len(desk.sent) == 1 and "CRQ-2" in desk.book.trader.shown.error
        await desk.poll(2)
        assert "CRQ-2" in desk.book.trader.shown.error
        assert len(desk.sent) == 1 and not desk.told(REJECTED)
        await desk.replaces("233")

    run(steps())
    assert desk.sent == [("1", Decimal(10)), ("2", Decimal(10))]
    assert not desk.book.trader.shown.error and desk.most() == 10


def test_a_replace_asked_for_while_the_first_is_on_its_way_is_named() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.hold = "replace"
        first = asyncio.ensure_future(desk.replaces("231"))
        await desk.venue.holding.wait()
        second = asyncio.ensure_future(desk.replaces("232"))
        await asyncio.sleep(0)
        desk.venue.release.set()
        await asyncio.gather(first, second)
        await desk.poll()

    run(steps())
    assert len(desk.sent) == 1 and not desk.told(REJECTED)
    assert "CRQ-2 was not sent" in desk.book.trader.shown.error


@pytest.mark.parametrize("new_orders", [True, False])
def test_a_quantity_is_not_worked_out_while_the_last_change_is_owed_to_the_book(
    new_orders: bool,
) -> None:
    desk = Desk("total", new_orders=new_orders)

    async def steps() -> None:
        await desk.places()
        desk.book.failing["ReportPlacement"] = ["timed out"] * 2
        await desk.replaces(quantity="12")
        await desk.replaces("232", quantity="14")
        assert len(desk.sent) == 1
        await desk.poll(3)
        await desk.replaces("233", quantity="14")

    run(steps())
    now = "2" if new_orders else "1"
    assert desk.sent == [("1", Decimal(12)), (now, Decimal(14))] and desk.most() == 14


@pytest.mark.parametrize("another_price", [False, True])
@pytest.mark.parametrize("new_orders", [False, True], ids=["in place", "a new order"])
@pytest.mark.parametrize("successor", [False, True], ids=["first order", "successor"])
def test_a_quantity_taken_before_a_restart_is_not_changed_twice(
    successor: bool, new_orders: bool, another_price: bool
) -> None:
    """10 to 12, taken by the venue and never told the book. The new process
    hears the request again. What the venue's listing shows is told and not
    asked for; a price it does not show is asked for, the quantity as it is. So
    is all of it where the order was replaced before: what a listing shows may
    then be that change's."""
    desk = Desk("total", new_orders=new_orders)

    async def steps() -> None:
        await (_successor(desk) if successor else desk.places())
        desk.venue.fails["replace"] = ["taken, unanswered"]
        await desk.replaces(quantity="12")
        if another_price:
            oid = desk.venue.on(PLC)[-1]
            desk.venue.held[oid] = desk.venue.priced(oid, "230.5")
        await desk.restarts()
        await desk.poll(3)

    run(steps())
    first, *again = desk.sent
    assert first == (("2", Decimal(8)) if successor else ("1", Decimal(12)))
    if another_price or successor or new_orders:
        now = str(1 + successor + new_orders)
        own = Decimal(12 if not successor else 6 if new_orders else 8)
        assert again == [(now, own)]
    else:
        assert not again
    assert desk.most() == 12 and desk.quantities() == [Decimal(12)]
    assert not desk.told(REJECTED) and not desk.book.trader.shown.error
    assert not desk.book.pending_changes(PLC)


@pytest.mark.parametrize("successor", [False, True], ids=["first order", "successor"])
def test_a_quantity_is_not_changed_where_the_order_is_not_what_the_book_says(
    successor: bool,
) -> None:
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await (_successor(desk) if successor else desk.places())
        desk.venue.fails["replace"] = ["taken, unanswered"]
        await desk.replaces(quantity="12")
        desk.book.of(PLC).change_requests[0].outcome = ops.CHANGE_REQUEST_OUTCOME_REJECTED
        await desk.restarts()
        await desk.replaces(quantity="14")

    run(steps())
    assert len(desk.sent) == 1 and desk.most() == 12
    assert "12" in desk.why() and "10" in desk.why()


def test_a_replace_waiting_when_a_cancel_is_asked_for_and_refused_is_named() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.fails["replace"] = ["unanswered"]
        await desk.replaces("231")
        await desk.replaces("232")
        desk.venue.fails["cancel"] = ["refused"]
        held = desk.book.of(PLC)
        held.CopyFrom(testing.asking(held, ops.PLACEMENT_CHANGE_KIND_CANCEL, "CRQ-3"))
        await desk.book.hear(held)
        await desk.poll()

    run(steps())
    assert len(desk.sent) == 1 and len(desk.told(REJECTED)) == 1
    assert "CRQ-2 stays open in the book" in desk.book.trader.shown.error


def test_a_stop_set_while_the_orders_are_read_for_a_replace_lets_none_go() -> None:
    desk = Desk("total")
    orders = desk.venue.orders

    async def steps() -> None:
        await desk.places()
        entry = ops.EntryMeta(entry_id="ENT-stop-1")
        target = ops.TradingInstructionTarget(account_id=testing.ACCOUNT)
        stop = ops.TradingInstruction(
            target=target, value=ops.TRADING_INSTRUCTION_VALUE_STOP, entry=entry
        )

        async def reading(code: str) -> Any:
            desk.book.instructions.append(stop)
            await desk.book.trader.on_trading_instruction_changed(
                SimpleNamespace(message=ops.TradingInstructionChangedEvent(instruction=stop))
            )
            desk.venue.orders = orders  # type: ignore[method-assign]
            return await orders(code)

        desk.venue.orders = reading  # type: ignore[method-assign]
        desk.venue.fails["cancel"] = ["refused"]
        await desk.replaces("231")

    run(steps())
    assert not desk.sent and PLC in desk.book.trader.held


def test_an_order_that_lists_more_than_the_book_holds_is_not_replaced() -> None:
    """4 of 10 filled, and the new order made for 10, not for the rest: at
    another price it would be asked for 10 again."""
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        await desk.fills("1", 4)
        await desk.replaces()
        desk.venue.held["2"] = replace(desk.venue.held["2"], quantity=Decimal(10))
        await desk.replaces("232")

    run(steps())
    assert len(desk.sent) == 1 and "14" in desk.why() and "10" in desk.why()
    assert PLC in desk.book.trader.shown.error


def test_a_change_back_is_asked_for_though_a_late_listing_shows_it_made() -> None:
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await desk.places()
        before = desk.venue.held["1"]
        await desk.replaces("231")
        now, desk.venue.held["1"] = desk.venue.held["1"], before
        desk.asks(limit_price=testing.money("230"))
        listed = desk.venue._listed

        def late() -> Any:
            answer = listed()
            desk.venue.held["1"] = now
            return answer

        desk.venue._listed = late  # type: ignore[method-assign]
        await desk.book.hear(desk.book.of(PLC))

    run(steps())
    assert len(desk.sent) == 2 and desk.venue.held["1"].limit == Decimal(230)


def test_a_replace_answered_before_a_restart_and_heard_again_is_let_be() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        late = desk.asks(limit_price=testing.money("231"))
        await desk.book.hear(late)
        await desk.restarts()
        await desk.book.hear(late)
        await desk.poll()

    run(steps())
    assert len(desk.sent) == 1 and not desk.book.trader.shown.error


def test_a_replace_waiting_is_dropped_with_its_order() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.fails["replace"] = ["unanswered"]
        await desk.replaces("231")
        await desk.replaces("232")
        desk.venue.state("1", status="canceled")
        await desk.poll(2)

    run(steps())
    assert len(desk.sent) == 1 and not desk.book.trader.shown.error
    assert desk.book.ends[PLC] == 1


def test_a_change_refused_after_a_replace_is_no_end_the_replace_gives_way_to() -> None:
    """The book refuses the replace's report by its code for long, and the
    venue refuses a cancel meanwhile: the order works on, at the new quantity."""
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await desk.places()
        desk.book.failing["ReportPlacement"] = ["claimed"] * (REFUSED_MOST + 2)
        await desk.replaces(quantity="12")
        desk.venue.fails["cancel"] = ["refused"]
        held = desk.book.of(PLC)
        held.CopyFrom(testing.asking(held, ops.PLACEMENT_CHANGE_KIND_CANCEL, "CRQ-2"))
        await desk.book.hear(held)
        await desk.poll(REFUSED_MOST + 3)

    run(steps())
    assert desk.quantities() and as_decimal(desk.book.of(PLC).quantity) == 12
    assert not desk.book.trader.shown.error


# ── What shows a change taken ─────────────────────────────────────────────


@pytest.mark.parametrize("restarts", [False, True])
@pytest.mark.parametrize("limit", ["", "231"], ids=["alone", "then a price"])
def test_the_time_in_force_sent_is_the_one_last_replaced_with(
    limit: str, restarts: bool
) -> None:
    """The book keeps the placement's first one, and no listing states one."""
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await desk.places()
        await desk.retimes(GTC)
        if restarts:
            await desk.restarts()
        await (desk.replaces(limit) if limit else desk.retimes(DAY))

    run(steps())
    assert len(desk.sent) == 2 and desk.venue.tifs["1"] == (GTC if limit else DAY)
    assert not desk.told(REJECTED) and not desk.book.pending_changes(PLC)


def test_a_change_no_listing_can_show_is_not_told_taken() -> None:
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await desk.places()
        desk.venue.fails["replace"] = ["unanswered"]
        await desk.retimes(GTC)
        await desk.poll(3)
        assert "CRQ-1" in desk.book.trader.shown.error
        desk.venue.state("1", status="canceled")
        await desk.poll()

    run(steps())
    assert not desk.told(REPLACED) and desk.book.ends[PLC] == 1
    assert not desk.book.trader.shown.error


@pytest.mark.parametrize("restarts", [False, True])
def test_a_change_back_is_asked_for_after_one_a_poll_showed_taken(restarts: bool) -> None:
    """The venue states no time an order changed, and its listing is late."""
    desk = Desk("total", new_orders=False)

    def untimed() -> None:
        desk.venue.held["1"] = replace(desk.venue.held["1"], updated_at=None)

    async def steps() -> None:
        await desk.places()
        untimed()
        before = desk.venue.held["1"]
        desk.venue.fails["replace"] = ["taken, unanswered"]
        await desk.replaces("231")
        untimed()
        await desk.poll()
        assert len(desk.told(REPLACED)) == 1
        if restarts:
            await desk.restarts()
        desk.venue.held["1"], now = before, desk.venue.held["1"]
        listed = desk.venue._listed

        def late() -> Any:
            answer = listed()
            desk.venue.held["1"] = now
            return answer

        desk.venue._listed = late  # type: ignore[method-assign]
        await desk.replaces("230")

    run(steps())
    assert len(desk.sent) == 2 and desk.venue.held["1"].limit == Decimal(230)


async def _asks_on_a_late_listing(desk: Desk, reply: str, **change: Any) -> None:
    """At 231 since a replace told the book; the next listing before a change
    shows it as before that, with its time. The change's reply is lost."""
    await desk.places()
    before = desk.venue.held["1"]
    await desk.replaces("231")
    await desk.poll()
    assert len(desk.told(REPLACED)) == 1
    now, listed = desk.venue.held["1"], desk.venue._listed

    def late() -> Any:
        desk.venue.held["1"] = before
        try:
            return listed()
        finally:
            desk.venue.held["1"], desk.venue._listed = now, listed  # type: ignore[method-assign]

    desk.venue._listed = late  # type: ignore[method-assign]
    desk.venue.fails["replace"] = [reply]
    await desk.book.hear(desk.asks(**change))
    await desk.poll(3)


def test_a_limit_a_late_listing_did_not_show_yet_shows_no_change_taken() -> None:
    """Asked for good till cancelled at the 231 it is at, and not taken: that
    the listing went from 230 to 231 says nothing of it."""
    desk = Desk("total", new_orders=False)
    run(_asks_on_a_late_listing(desk, "unanswered", limit_price=testing.money("231"),
                                time_in_force=GTC))  # fmt: skip
    assert desk.venue.tifs["1"] == DAY
    assert len(desk.told(REPLACED)) == 1 and "CRQ-2" in desk.book.trader.shown.error


def test_a_change_back_taken_is_told_though_a_listing_before_it_was_late() -> None:
    desk = Desk("total", new_orders=False)
    run(_asks_on_a_late_listing(desk, "taken, unanswered", limit_price=testing.money("230")))
    assert desk.venue.held["1"].limit == Decimal(230)
    assert len(desk.told(REPLACED)) == 2 and not desk.book.trader.shown.error


def test_a_replace_refused_of_an_order_that_is_not_as_the_book_has_it_is_named() -> None:
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await desk.places()
        desk.venue.held["1"] = desk.venue.priced("1", "229")
        desk.venue.fails["replace"] = ["refused"]
        await desk.replaces("232")

    run(steps())
    assert len(desk.told(REJECTED)) == 1
    assert "229" in desk.book.trader.shown.error and "230" in desk.book.trader.shown.error


# ── A listing behind what is known ────────────────────────────────────────


@pytest.mark.parametrize("timed", [True, False])
@pytest.mark.parametrize("declared", ["leaves", ""])
def test_a_listing_behind_a_fill_booked_sends_no_quantity(declared: str, timed: bool) -> None:
    """A fill of 3 the venue streamed is booked, and the next listing shows
    none: 10 asked for as what is left would be 13 in all."""
    desk = Desk(declared, counts="leaves", new_orders=False)

    async def steps() -> None:
        await desk.places()
        before = desk.venue.held["1"]
        await desk.fills("1", 3, read=False)
        now = desk.venue.held["1"]
        await desk.book.trader.on_update("fill", now, None, "")
        assert desk.book.stands(placement=PLC)[0] == 3
        listed = desk.venue._listed

        def late() -> Any:
            desk.venue.held["1"] = before if timed else replace(before, updated_at=None)
            try:
                return listed()
            finally:
                desk.venue.held["1"] = now

        desk.venue._listed = late  # type: ignore[method-assign]
        await desk.replaces()
        assert not desk.sent
        desk.venue._listed = listed  # type: ignore[method-assign]
        await desk.poll()

    run(steps())
    assert not desk.sent and len(desk.told(REJECTED)) == 1 and desk.most() == 10


def test_a_replace_waits_for_a_fill_the_book_has_not_answered() -> None:
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await desk.places()
        desk.book.away[PLC] = "claimed"
        await desk.fills("1", 3)
        await desk.replaces()
        assert not desk.sent and "CRQ-1" in desk.book.trader.shown.error
        desk.book.away.clear()
        await desk.poll(2)

    run(steps())
    assert desk.sent == [("1", Decimal(10))] and not desk.book.trader.shown.error


# ── The venue and the book agree first ────────────────────────────────────


@pytest.mark.parametrize(("declared", "left_out"), [("total", True), ("none", False)])
def test_no_price_is_changed_of_an_order_for_more_than_the_book_has(
    declared: str, left_out: bool
) -> None:
    desk = Desk(declared, left_out=left_out, new_orders=False)

    async def steps() -> None:
        await desk.places()
        desk.venue.held["1"] = replace(desk.venue.held["1"], quantity=Decimal(12))
        await desk.replaces()

    run(steps())
    assert not desk.sent and "12" in desk.why() and "10" in desk.why()
    assert PLC in desk.book.trader.shown.error


def test_a_replace_taken_and_untold_is_not_closed_by_the_price_after_it() -> None:
    """10 to 12 is taken and never told; a new process hears the price that
    waited behind it."""
    desk = Desk("total", left_out=True, new_orders=False)

    async def steps() -> None:
        await desk.places()
        desk.venue.fails["replace"] = ["taken, unanswered"]
        await desk.replaces(quantity="12")
        await desk.replaces("232")
        await desk.restarts()
        await desk.poll()

    run(steps())
    assert len(desk.sent) == 1 and not desk.told(REPLACED)
    assert "12" in desk.book.trader.shown.error


# ── Filled before a replace was told ──────────────────────────────────────


@pytest.mark.parametrize("restarts", [False, True])
def test_a_reduction_taken_and_filled_whole_is_told_or_named(restarts: bool) -> None:
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await desk.places()
        desk.venue.fails["replace"] = ["taken, unanswered"]
        await desk.replaces("", quantity="6")
        await desk.fills("1", 6, read=False)
        if restarts:
            await desk.restarts()
        await desk.poll(2)

    run(steps())
    assert desk.venue.held["1"].status == "filled"
    error = desk.book.trader.shown.error
    if restarts:
        # Which request it was, no process knows: a person looks.
        assert not desk.told(REPLACED) and PLC in error and "for 10" in error
    else:
        assert desk.quantities() == [Decimal(6)] and not error
        assert not desk.book.placement_open(PLC)


def test_a_venues_own_replacement_is_restated_by_what_the_venue_lists_filled() -> None:
    """Of 4 filled one is taken back as the venue replaces the order: the new
    one's 7 and the 3 left are 10, whatever the book still holds."""
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        await desk.fills("1", 4)
        desk.venue.true["1"].prints[-1] = (Decimal(3), Decimal(230))
        desk.venue.state("1")
        desk.venue.replaced("1")
        desk.book.failing["ReportExecution"] = ["timed out"]
        await desk.poll(3)

    run(steps())
    assert desk.quantities(RESTATED) == [Decimal(10)] and desk.most() == 10


@pytest.mark.parametrize("asked", ["before the fill", "once filled"])
def test_a_replace_that_waited_when_its_order_filled_is_sent_once_the_fill_is_taken_back(
    asked: str,
) -> None:
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await desk.places()
        if asked == "before the fill":
            desk.venue.unread = 1
            await desk.replaces("231")
            assert "CRQ-1" in desk.book.trader.shown.error
        desk.venue.true["1"].prints.append((Decimal(10), Decimal(230)))
        desk.venue.state("1")
        await desk.book.trader.on_update("fill", desk.venue.held["1"], None, "")
        await desk.poll()
        if asked == "once filled":
            await desk.replaces("231")
        assert not desk.sent and desk.book.pending_changes(PLC)
        desk.venue.true["1"].prints[-1] = (Decimal(4), Decimal(230))
        desk.venue.state("1")
        await desk.poll(3)

    run(steps())
    assert len(desk.sent) == 1 and desk.venue.held["1"].limit == Decimal(231)
    assert not desk.book.pending_changes(PLC) and not desk.book.trader.shown.error
