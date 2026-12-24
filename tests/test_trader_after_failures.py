"""What the Trader books, reports and cancels after a restart, an accept, a
replacement or a fill taken back, when a read or a report failed meanwhile.
Each was wrong once; `test_trader_sequences.py` searches for more."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest

from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import connectivity
from meridian.roles.connectivity import VenueOrder, VenueRefused, VenueUnanswered, testing
from meridian.roles.connectivity._trader import ENDED_POLLS
from meridian.suites import Recorder
from test_connectivity_trader import FakeVenue, Rig, run
from test_fills_read_from_the_book import (
    OVERLOADED,
    PLC,
    TWO,
    Keyed,
    in_book,
    placed_rig,
    polled,
    refused,
    two_placed,
)

AFTER_ACCEPT = "PLC-02JAE00000000000000000001"


def states(venue: FakeVenue, oid: str, filled: str, average: str, **more: Any) -> None:
    """Order `oid` as the venue now lists it, changed a second later."""
    held = venue.held[oid]
    at = (held.updated_at or testing.NOW) + timedelta(seconds=1)
    venue.held[oid] = replace(held, filled=Decimal(filled), average=Decimal(average),
                              last_fill=None, updated_at=at, **more)  # fmt: skip


def outside(venue: FakeVenue, filled: str = "0", quantity: str = "20", **more: Any) -> None:
    """Order 90, placed outside the platform."""
    venue.held["90"] = VenueOrder("90", "", "partially_filled", symbol="AAPL", side="buy",
                                  quantity=Decimal(quantity), filled=Decimal(filled),
                                  average=Decimal(230) if filled != "0" else None,
                                  updated_at=testing.NOW, **more)  # fmt: skip


def outside_rig(filled: str = "0") -> Keyed:
    """A rig that has read its account once, order 90 at `filled` then."""
    rig = Keyed(Recorder("broker"), broker=FakeVenue("ACC-NUMBER-1"))
    outside(rig.fake, filled)
    run(rig.poll())
    return rig


def stood(rig: Rig, order: str = "") -> list[tuple[str, str]]:
    """Each fill standing in the book (of `order`): its quantity and price."""
    closed = {e.supersedes for e in rig.executions if e.supersedes}
    return [
        (str(as_decimal(e.quantity)), str(as_decimal(e.price.amount)))
        for e in rig.executions
        if e.execution_id not in closed
        and as_decimal(e.quantity)
        and (not order or e.venue_order_id == order)
    ]


def restarted(rig: Rig) -> None:
    rig.trader = rig.make()
    run(rig.trader.start())


def ended(rig: Rig, pid: str = PLC) -> int:
    done = (ops.PLACEMENT_EVENT_CANCELLED, ops.PLACEMENT_EVENT_EXPIRED)
    return sum(
        p.placement_id == pid and p.event in done for p in rig.recorder.on("ReportPlacement")
    )


def failing(rig: Rig, row: str, times: int, answers: Any) -> None:
    """The book's next `times` answers to `row` are failures."""
    left = [refused(*OVERLOADED) for _ in range(times)]

    def answered(asked: Any) -> Any:
        if left:
            raise left.pop()
        return answers(asked)

    rig.recorder.answer(row, answered)


# ── The price of a fill ───────────────────────────────────────────────────


def test_after_a_restart_a_fill_is_priced_from_what_the_book_holds() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    states(rig.fake, "1", "5", "230", status="partially_filled")
    run(rig.poll())
    rig.holds(rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1"))
    restarted(rig)
    states(rig.fake, "1", "8", "230")
    run(rig.poll())
    assert stood(rig) == [("5", "230"), ("3", "230")]


def test_after_a_fill_is_taken_back_the_next_is_priced_from_what_stands() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    for filled, average in (("5", "230"), ("8", "233"), ("5", "230"), ("8", "230")):
        states(rig.fake, "1", filled, average, status="partially_filled")
        run(rig.poll())
    assert stood(rig) == [("5", "230"), ("3", "230")]


def test_a_bust_of_fills_whose_average_does_not_divide_is_booked() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    for filled, average in (("4", "230"), ("7", "230.4285714286"), ("4", "230")):
        states(rig.fake, "1", filled, average, status="partially_filled")
        polled(rig)
    assert in_book(rig) == Decimal(4) and not rig.trader.shown.error


def test_a_fill_found_in_the_book_leaves_the_next_ones_price_right(tmp_path: Any) -> None:
    rig = Keyed(Recorder("broker"), broker=FakeVenue("ACC-NUMBER-1"))
    rig.watched = connectivity.Watched(tmp_path / "originated.json")
    rig.trader = rig.make()
    outside(rig.fake, "2")
    run(rig.poll())
    states(rig.fake, "90", "11", "239")
    rig.lose = 1
    polled(rig)
    for _ in range(2):
        rig.watched = connectivity.Watched(tmp_path / "originated.json")
        restarted(rig)
        run(rig.poll())
    states(rig.fake, "90", "14", "239")
    run(rig.poll())
    assert stood(rig) == [("9", "241"), ("3", "239")]


# ── An order no placement names ───────────────────────────────────────────


def test_a_fill_on_no_placement_taken_back_in_part_leaves_the_rest() -> None:
    rig = outside_rig()
    states(rig.fake, "90", "2", "230")
    run(rig.poll())
    states(rig.fake, "90", "1", "230")
    run(rig.poll(2))
    assert stood(rig, "90") == [("1", "230")]


def test_an_accounts_first_read_that_fails_leaves_its_orders_history() -> None:
    rig = Keyed(Recorder("broker"), broker=FakeVenue("ACC-NUMBER-1"))
    outside(rig.fake, "5", placed_at=testing.NOW, filled_at=testing.NOW)
    reads = rig.fake.orders
    failed = [VenueUnanswered("timed out", "")]

    def orders(code: str) -> Any:
        if failed:
            raise failed.pop()
        return reads(code)

    rig.fake.orders = orders  # type: ignore[method-assign]
    run(rig.poll(2))
    states(rig.fake, "90", "7", "230", filled_at=testing.NOW)
    run(rig.poll())
    assert stood(rig, "90") == [("2", "230")]


def test_a_key_held_under_another_request_derives_nothing_until_a_read_shows_it() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    rig.hide = True
    states(rig.fake, "1", "5", "230", status="partially_filled")
    run(rig.poll())
    rig.holds(rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1"))
    # A new process, a read still behind, and the fill stated otherwise.
    restarted(rig)
    (key,) = rig.keys
    rig.keys[key] = (b"as the first process sent it", rig.keys[key][1])
    run(rig.poll())
    rig.hide = False
    states(rig.fake, "1", "8", "230")
    run(rig.poll())
    assert len(rig.recorded()) == 1, "nothing derived while the read lacks the fill"
    rig.executions += rig.unseen
    rig.unseen = []
    run(rig.poll())
    assert in_book(rig) == Decimal(8) and not rig.trader.shown.error


# ── An accept ─────────────────────────────────────────────────────────────


def accept(rig: Rig) -> None:
    """A person's accept: a placement of the fills on order 90 in the book."""
    for each in rig.executions:
        if each.venue_order_id == "90" and as_decimal(each.quantity):
            each.placement_id = AFTER_ACCEPT
    placement = rig.placement(
        AFTER_ACCEPT, state=ops.PLACEMENT_STATE_FILLED, venue_order_id="90"
    )
    rig.holds(placement)
    run(rig.hear(placement))


def on(rig: Rig, pid: str) -> Decimal:
    return connectivity.filled_in_book(pid, rig.executions)


def test_an_accept_while_the_book_cannot_be_read_is_taken_up_later() -> None:
    rig = outside_rig()
    states(rig.fake, "90", "5", "230")
    run(rig.poll())
    failing(rig, "ListOrders", 1, rig._listed)
    accept(rig)
    states(rig.fake, "90", "8", "230")
    run(rig.poll(3))
    assert on(rig, AFTER_ACCEPT) == Decimal(8), "the next fill is the placement's"
    assert not rig.trader.shown.error


def test_an_accept_while_a_fill_is_kept_books_that_fill_once() -> None:
    rig = outside_rig()
    states(rig.fake, "90", "5", "230")
    run(rig.poll())
    rig.away["90"] = refused(*OVERLOADED)
    states(rig.fake, "90", "8", "230")
    polled(rig)
    accept(rig)
    states(rig.fake, "90", "10", "230")
    polled(rig)
    rig.away.clear()
    run(rig.poll(3))
    total = sum(Decimal(q) for q, _ in stood(rig, "90"))
    assert total == Decimal(10) and not rig.trader.shown.error


# ── A replacement ─────────────────────────────────────────────────────────


def test_a_fill_made_as_its_order_is_replaced_is_booked() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    rig.fake.statuses = {**FakeVenue.statuses, "replaced": connectivity.REPLACED}
    states(rig.fake, "1", "4", "230", status="partially_filled")
    run(rig.poll())
    # Followed from the venue's update; what it filled last is only listed.
    states(rig.fake, "1", "7", "230", status="replaced", replaced_by="2")
    rig.fake.held["2"] = VenueOrder("2", "", "open", symbol="AAPL", side="buy",
                                    quantity=Decimal(3), replaces="1",
                                    updated_at=testing.NOW)  # fmt: skip
    worked = rig.trader.working[PLC]
    run(rig.trader._replaced(worked, rig.fake.held["2"], Decimal(10), None, "trading/r.json"))
    states(rig.fake, "2", "3", "230", status="filled")
    run(rig.poll(2))
    assert in_book(rig) == Decimal(10)


# ── A fill taken back once the order ended ────────────────────────────────


def test_a_bust_is_not_given_up_while_the_book_cannot_be_read() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    states(rig.fake, "1", "10", "230", status="filled")
    run(rig.poll())
    states(rig.fake, "1", "6", "230", status="filled")
    failing(rig, "ListOrders", 3 * ENDED_POLLS + 3, rig._listed)
    polled(rig, ENDED_POLLS + 2)
    rig.recorder.answer("ListOrders", rig._listed)
    polled(rig, 2)
    assert in_book(rig) == Decimal(6)


def test_an_order_filled_then_taken_back_and_cancelled_is_ended() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    states(rig.fake, "1", "10", "230", status="filled")
    run(rig.poll())
    states(rig.fake, "1", "6", "230", status="partially_filled")
    run(rig.poll())
    states(rig.fake, "1", "6", "230", status="canceled")
    run(rig.poll(2))
    assert in_book(rig) == Decimal(6) and ended(rig) == 1


# ── A placement's events ──────────────────────────────────────────────────


def test_an_end_whose_report_failed_is_reported_again_as_the_same_act() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    states(rig.fake, "1", "0", "230", status="canceled")
    answered: list[Any] = []

    def reported(asked: Any) -> Any:
        answered.append(asked)
        if len(answered) == 1:
            raise refused(*OVERLOADED)
        return ops.ReportPlacementResult()

    rig.recorder.answer("ReportPlacement", reported)
    polled(rig, 3)
    ends = [a for a in answered if a.event == ops.PLACEMENT_EVENT_CANCELLED]
    assert len(ends) == 2 and ends[0] == ends[1] and ends[0].idempotency_key


def test_a_placement_whose_first_read_failed_is_sent_at_the_next() -> None:
    rig = Rig(Recorder("broker"))
    held = rig.placement()
    run(rig.trader.start())
    failing(rig, "ListOrders", 1, rig._listed)
    rig.holds(held)
    run(rig.hear(held))
    run(rig.poll())
    assert [a for a in rig.fake.asked if a[0] == "place"] == [("place", PLC)]


# ── A trading stop ────────────────────────────────────────────────────────


def test_a_stop_cancels_every_order_though_the_first_report_fails() -> None:
    rig = two_placed()
    failing(rig, "RequestPlacementChange", 1, lambda _: ops.RequestPlacementChangeResult())
    run(rig.instruct(ops.TRADING_INSTRUCTION_VALUE_STOP))
    assert {a for a in rig.fake.asked if a[0] == "cancel"} == {("cancel", "1"), ("cancel", "2")}
    run(rig.poll())
    asked = {a.placement_id for a in rig.recorder.on("RequestPlacementChange")}
    assert asked == {PLC, TWO}


def test_a_stops_cancels_do_not_wait_for_a_poll() -> None:
    rig = two_placed()

    async def held() -> None:
        async with rig.trader._lock:
            stop = asyncio.ensure_future(rig.instruct(ops.TRADING_INSTRUCTION_VALUE_STOP))
            for _ in range(200):
                await asyncio.sleep(0.005)
                if sum(a[0] == "cancel" for a in rig.fake.asked) == 2:
                    break
            sent = sum(a[0] == "cancel" for a in rig.fake.asked)
        await stop
        assert sent == 2, "sent while a poll holds the Trader"

    run(held())


@pytest.mark.parametrize("during", ["its read", "its send"])
def test_a_stop_heard_while_a_placement_is_being_sent_leaves_nothing_working(
    during: str,
) -> None:
    rig = Keyed(Recorder("broker"))
    stop = ops.TradingInstruction(
        target=ops.TradingInstructionTarget(instance_id=rig.instance),
        value=ops.TRADING_INSTRUCTION_VALUE_STOP,
        entry=ops.EntryMeta(entry_id="ENT-stop-1"),
    )
    place = rig.fake.place

    def resolved(_: Any) -> Any:
        if during == "its read":
            rig.trader._hold(stop)
        return ops.ResolveInstrumentResult(
            found=True, instrument=testing.instrument("AAPL", rig.fake.source)
        )

    def placing(code: str, asked: Any) -> Any:
        if during == "its send":
            rig.trader._hold(stop)
        return place(code, asked)

    rig.recorder.answer("ResolveInstrument", resolved)
    rig.fake.place = placing  # type: ignore[method-assign]
    placed_rig(rig)
    asked = [a[0] for a in rig.fake.asked]
    assert asked == ([] if during == "its read" else ["place", "cancel"])
    assert (PLC in rig.trader.held) == (during == "its read")


@pytest.mark.parametrize(
    "how", [VenueRefused("429", "slow down", ""), VenueUnanswered("timed out", "")]
)
def test_a_placement_is_not_rejected_for_accounts_that_were_not_read(how: Exception) -> None:
    rig = Keyed(Recorder("broker"))
    read, failing = rig.fake.accounts, [how, how, how]

    def accounts() -> tuple[str, ...]:
        if failing:
            raise failing.pop()
        return read()

    rig.fake.accounts = accounts  # type: ignore[method-assign]
    held = rig.placement()
    rig.holds(held)
    run(rig.hear(held))
    assert not rig.recorder.on("ReportPlacement") and not rig.fake.asked
    assert PLC in rig.trader.shown.error and "accounts" in rig.trader.shown.error
    polled(rig, 3)
    told = [p.event for p in rig.recorder.on("ReportPlacement")]
    assert told == [ops.PLACEMENT_EVENT_ACKNOWLEDGED]
    assert rig.fake.asked == [("place", PLC)] and not rig.trader.shown.error


def test_an_accepts_placement_queued_again_by_a_bust_is_never_sent() -> None:
    """Core opens an accept's placement queued, filled by its fills alone, so
    one of them taken back has it queued again (`orders.rs`,
    `Act::PlacementOpened`): here with what the plugin watched not kept."""
    rig = Keyed(Recorder("broker"))
    held = rig.placement(
        AFTER_ACCEPT, state=ops.PLACEMENT_STATE_QUEUED, venue_order_id="90", quantity="5"
    )
    rig.holds(held)
    run(rig.hear(held))
    polled(rig, 2)
    assert rig.fake.asked == []
    assert AFTER_ACCEPT in rig.trader.shown.error and "90" in rig.trader.shown.error
    held.status.state = ops.PLACEMENT_STATE_FILLED
    run(rig.hear(held))
    polled(rig)
    assert not rig.trader.shown.error


@pytest.mark.parametrize("then", ["the same process", "a new one"])
def test_a_fill_on_no_placement_is_taken_back_though_no_read_lists_it(then: str) -> None:
    """A sidecar lists a plugin of the connectivity role alone the executions
    of its placements only (`typed.rs`, `directed_orders`)."""
    rig = outside_rig("2")
    listed = rig._listed

    def narrowed(asked: Any) -> Any:
        answer = listed(asked)
        mine = [e for e in answer.executions if e.placement_id]
        del answer.executions[:]
        answer.executions.extend(mine)
        return answer

    rig.recorder.answer("ListOrders", narrowed)
    for filled, average in (("5", "231"), ("9", "232")):
        states(rig.fake, "90", filled, average)
        polled(rig)
    if then == "a new one":
        again = connectivity.Watched(None)
        again.since = dict(rig.trader.watched.since)
        for oid, order in rig.trader.watched.orders.items():
            again.orders[oid] = type(order).of(order.held())
        rig.trader = rig.make()
        rig.trader.watched = again
        run(rig.trader.start())
    states(rig.fake, "90", "5", "231")
    polled(rig, 2)
    first, second, bust = rig.executions
    assert [as_decimal(e.quantity) for e in (first, second)] == [Decimal(3), Decimal(4)]
    assert bust.supersedes == second.execution_id and not as_decimal(bust.quantity)
    assert not rig.trader.shown.error


def test_an_accepted_fill_only_its_orders_record_carries_is_found() -> None:
    """A page's own list holds the executions of the placements on that page
    alone; an order's record holds each of its own."""
    rig = outside_rig()
    states(rig.fake, "90", "5", "230")
    rig.lose = 1
    run(rig.poll())
    # The book holds it under another request: its raw record's key, say.
    ((key, (_, answered)),) = rig.keys.items()
    rig.keys[key] = (b"another", answered)
    accept(rig)
    listed = rig._listed

    def narrowed(asked: Any) -> Any:
        answer = listed(asked)
        del answer.executions[:]
        return answer

    rig.recorder.answer("ListOrders", narrowed)
    polled(rig, 2)
    assert AFTER_ACCEPT in rig.trader.working and not rig.trader.shown.error
    states(rig.fake, "90", "8", "230")
    polled(rig)
    assert on(rig, AFTER_ACCEPT) == Decimal(8)
