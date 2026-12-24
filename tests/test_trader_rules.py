"""Four rules the connectivity `Trader` keeps, each with the cases that broke
it: an inferred price, what the book is told and in what order, a trading stop
as a standing state, and nothing failing unseen."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import grpc
import pytest

from meridian._run import _Hearing
from meridian.errors import CallFailed, MeridianError
from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import connectivity
from meridian.roles.connectivity import (
    Originated,
    Sent,
    VenueOrder,
    VenueRefused,
    VenueUnanswered,
    testing,
)
from meridian.roles.connectivity._trader import CANCEL_POLLS
from meridian.suites import Recorder
from meridian.v1 import sidecar_pb2
from test_connectivity_trader import FakeVenue
from test_fills_read_from_the_book import (
    OVERLOADED,
    PLC,
    TWO,
    Keyed,
    placed_rig,
    polled,
    refused,
)
from test_step_3d_once import _picked, _rfq_rig
from test_trader_after_failures import (
    AFTER_ACCEPT,
    ended,
    outside_rig,
    restarted,
    states,
    stood,
)

STOP = ops.TRADING_INSTRUCTION_VALUE_STOP
ACTIVE = ops.TRADING_INSTRUCTION_VALUE_ACTIVE
CANCEL = ops.PLACEMENT_CHANGE_KIND_CANCEL
REPLACE = ops.PLACEMENT_CHANGE_KIND_REPLACE
#: What core answers for a book whose database failed a moment: no code.
OUTAGE = grpc.StatusCode.ABORTED
CLAIMED = (grpc.StatusCode.ABORTED, sidecar_pb2.REFUSAL_REASON_CLAIMED)


def run(work: Any) -> None:
    asyncio.run(asyncio.wait_for(work, 10))


def cancels(rig: Any) -> list[str]:
    return [oid for act, oid in rig.fake.asked if act == "cancel"]


def told(rig: Any) -> list[str]:
    """What the book was told of placements, in the order it was told."""
    said: list[str] = []

    def event(asked: Any) -> Any:
        said.append(ops.PlacementEvent.Name(asked.event).removeprefix("PLACEMENT_EVENT_"))
        return ops.ReportPlacementResult()

    def request(asked: Any) -> Any:
        said.append("request")
        return ops.RequestPlacementChangeResult()

    rig.recorder.answer("ReportPlacement", event)
    rig.recorder.answer("RequestPlacementChange", request)
    return said


async def until(true: Callable[[], bool]) -> None:
    for _ in range(400):
        if true():
            return
        await asyncio.sleep(0.005)
    raise AssertionError("it never came")


def instruction(value: int = STOP, *, account: str = "", at: int = 0) -> ops.TradingInstruction:
    target = ops.TradingInstructionTarget(account_id=account, instance_id="broker")
    return ops.TradingInstruction(
        target=target, value=value, entry=ops.EntryMeta(entry_id="ENT-stop-1"),  # type: ignore[arg-type]
        last_change=ops.JournalRef(partition="control", sequence=at),
    )  # fmt: skip


def heard(message: Any) -> Any:
    return SimpleNamespace(message=message)


# ── An inferred price ─────────────────────────────────────────────────────


def large(quantity: str = "20000") -> Keyed:
    rig = Keyed(Recorder("broker"))
    held = rig.placement(quantity=quantity)
    rig.holds(held)
    run(rig.hear(held))
    return rig


def test_a_rounded_average_never_prices_a_fill_far_from_it() -> None:
    rig = large()
    rig.fake.fill("1", "10000", "10.004")
    rig.fake.held["1"] = replace(rig.fake.held["1"], average=Decimal("10.00"))
    run(rig.poll())
    states(rig.fake, "1", "10001", "10.00")
    run(rig.poll())
    assert stood(rig) == [("10000", "10.004"), ("1", "10")]


def test_a_rounded_average_prices_a_fill_after_a_restart() -> None:
    rig = large()
    rig.fake.fill("1", "10000", "10.004")
    rig.fake.held["1"] = replace(rig.fake.held["1"], average=Decimal("10.00"))
    run(rig.poll())
    rig.holds(rig.placement(quantity="20000", state=ops.PLACEMENT_STATE_WORKING,
                            venue_order_id="1"))  # fmt: skip
    states(rig.fake, "1", "10001", "10.00")
    restarted(rig)
    run(rig.poll())
    assert stood(rig) == [("10000", "10.004"), ("1", "10")]


def test_fills_on_a_rounded_average_stay_with_the_venues_total() -> None:
    rig, paid = large(), Decimal(0)
    for n in range(1, 101):
        paid += 100 * (10 + Decimal(n) / 100)
        states(rig.fake, "1", str(n * 100), str(round(paid / (n * 100), 2)))
        run(rig.poll())
    booked = sum((Decimal(q) * Decimal(p) for q, p in stood(rig)), Decimal(0))
    assert abs(booked - paid) / 10000 <= Decimal("0.02")
    assert all(Decimal(p) > 9 for _, p in stood(rig))


def test_an_average_corrected_between_fills_is_what_the_next_is_priced_from() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    for filled, average in (("5", "230"), ("5", "229"), ("8", "229")):
        states(rig.fake, "1", filled, average, status="partially_filled")
        run(rig.poll())
    assert stood(rig) == [("5", "230"), ("3", "229")]


def test_an_average_of_nothing_on_a_filled_quantity_books_no_price() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    states(rig.fake, "1", "5", "0", status="partially_filled")
    run(rig.poll())
    assert stood(rig) == [] and PLC in rig.trader.shown.error
    states(rig.fake, "1", "5", "230")
    run(rig.poll())
    assert stood(rig) == [("5", "230")] and not rig.trader.shown.error


def test_a_price_truly_below_nothing_is_booked() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    for filled, average in (("5", "0.30"), ("10", "-0.10")):
        states(rig.fake, "1", filled, average, status="partially_filled")
        run(rig.poll())
    assert stood(rig) == [("5", "0.3"), ("5", "-0.5")]


def test_an_outside_orders_average_of_nothing_is_named() -> None:
    rig = outside_rig()
    states(rig.fake, "90", "5", "0")
    run(rig.poll())
    assert stood(rig) == [] and "90" in rig.trader.shown.error


# ── What the book is told, and in what order ──────────────────────────────


def test_an_unknown_outcome_the_book_never_answered_is_said_after_a_restart(
    tmp_path: Path,
) -> None:
    rig = Keyed(Recorder("broker"), sent=Sent(tmp_path / "sent.json"))

    def lost(code: str, asked: Any) -> Any:
        raise VenueUnanswered("timed out", "")

    rig.fake.place = lost  # type: ignore[method-assign]
    rig.recorder.answer("ReportPlacement", _raising(refused(*OVERLOADED)))
    placed_rig(rig)
    rig.sent = Sent(tmp_path / "sent.json")
    said = told(rig)
    restarted(rig)
    run(rig.poll(2))
    assert said == ["OUTCOME_UNKNOWN"]


def _raising(failed: Exception) -> Any:
    def answered(_: Any) -> Any:
        raise failed

    return answered


class Slow(FakeVenue):
    """A broker whose reply to a cancel, or a replace, is held. A replace
    makes a new order, the old one `replaced`, as Alpaca's does
    (https://docs.alpaca.markets/reference/patchorderbyorderid-1)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.reply = asyncio.Event()
        self.hold = ""
        self.new_orders = False
        self.statuses = {
            **FakeVenue.statuses,
            "suspended": connectivity.SUSPENDED,
            "replaced": connectivity.REPLACED,
        }

    async def cancel(self, code: str, order_id: str) -> str:  # type: ignore[override]
        key = super().cancel(code, order_id)
        if self.hold == "cancel":
            await self.reply.wait()
        return key

    async def replace(  # type: ignore[override]
        self, code: str, order: Any, order_id: str, change: Any
    ) -> tuple[VenueOrder | None, str]:
        self.asked.append(("replace", order_id))
        now = replace(self.held[order_id], order_id="2", replaces=order_id)
        self.held["2"] = now
        old = replace(self.held[order_id], status="replaced", replaced_by="2")
        self.held[order_id] = old
        if self.hold == "replace":
            await self.reply.wait()
        return now, ""


def slow(hold: str = "") -> Any:
    rig = Keyed(Recorder("broker"), broker=Slow(Keyed.code))
    placed_rig(rig)
    rig.fake.hold = hold
    return rig


def test_a_stops_request_reaches_the_book_before_the_cancel_it_made() -> None:
    rig = slow("cancel")
    said = told(rig)

    async def held() -> None:
        stop = asyncio.ensure_future(rig.instruct(STOP))
        await until(lambda: cancels(rig) == ["1"])
        await rig.poll()
        rig.fake.reply.set()
        await stop
        await rig.poll()

    run(held())
    assert said == ["request", "CANCELLED"]


def test_a_cancel_refused_on_the_stream_before_its_reply_is_no_fact() -> None:
    rig = slow("cancel")
    said = told(rig)

    async def held() -> None:
        stop = asyncio.ensure_future(rig.instruct(STOP))
        await until(lambda: cancels(rig) == ["1"])
        rig.fake.held["1"] = works = replace(rig.fake.held["1"], status="open")
        await rig.trader.on_update("order_cancel_rejected", works, None, "")
        rig.fake.reply.set()
        await stop
        rig.fake.hold = ""
        await rig.poll(2)

    run(held())
    assert cancels(rig) == ["1", "1"] and said == ["request", "CANCELLED"]


def test_each_refusal_of_a_stops_cancel_ends_a_request_the_book_holds() -> None:
    """One with none pending is the placement's own rejection to the book."""
    rig = slow()
    said = told(rig)

    async def refusing() -> None:
        await rig.instruct(STOP)
        for _ in range(3):
            rig.fake.held["1"] = works = replace(rig.fake.held["1"], status="open")
            await rig.trader.on_update("order_cancel_rejected", works, None, "")
            await rig.trader.on_update("order_cancel_rejected", works, None, "")
            await rig.poll()

    run(refusing())
    keys = [a.idempotency_key for a in rig.recorder.on("RequestPlacementChange")]
    assert len(set(keys)) == len(keys) == said.count("request")
    assert said[:6] == ["request", "REJECTED"] * 3


@pytest.mark.parametrize("another_process", [False, True])
def test_a_stops_own_request_read_back_is_not_a_cancel_the_ems_asked_for(
    another_process: bool,
) -> None:
    """One refusal, told once: a second is the placement's own rejection to
    the book, which shows its quantity free while the order works."""
    rig = slow()
    said = told(rig)
    run(rig.instruct(STOP))
    held = testing.asking(rig.orders[0].placements[0], CANCEL)
    held.change_requests[0].entry.actor.venue.instance_id = rig.instance
    held.venue_order_id, held.status.state = "1", ops.PLACEMENT_STATE_WORKING
    rig.orders[0].placements[0].CopyFrom(held)
    rig.fake.held["1"] = works = replace(rig.fake.held["1"], status="open")
    run(rig.instruct(ACTIVE))
    sent = cancels(rig)
    if another_process:
        restarted(rig)
    run(rig.hear(held))
    run(rig.trader.on_update("order_cancel_rejected", works, None, ""))
    run(rig.poll(2))
    assert said == ["request", "REJECTED"] and cancels(rig) == sent == ["1"]


@pytest.mark.parametrize("another_process", [False, True])
@pytest.mark.parametrize(("left", "whole"), [(Decimal(6), Decimal(10)), (None, None)])
def test_the_venues_own_replacement_carries_what_the_order_before_it_filled(
    left: Decimal | None, whole: Decimal | None, another_process: bool
) -> None:
    """The placement is for both: 4 filled of the one replaced and 6 of the
    one that works. A venue that states no quantity changes none."""
    rig = Keyed(Recorder("broker"))
    rig.fake.statuses = {**rig.fake.statuses, "replaced": connectivity.REPLACED}
    placed_rig(rig)
    rig.fake.fill("1", "4", "230")
    run(rig.poll())
    if another_process:
        # So does a replace the venue took and no process told the book of.
        held = rig.orders[0].placements[0]
        held.venue_order_id, held.status.state = "1", ops.PLACEMENT_STATE_WORKING
        restarted(rig)
    old = rig.fake.held["1"]
    rig.fake.held["1"] = replace(old, status="replaced", replaced_by="2")
    rig.fake.held["2"] = VenueOrder("2", "", "open", symbol="AAPL", side="buy",
                                    replaces="1", quantity=left)  # fmt: skip
    run(rig.poll(2))
    (said,) = [
        each for each in rig.recorder.on("ReportPlacement")
        if each.event == ops.PLACEMENT_EVENT_RESTATED
    ]  # fmt: skip
    stated = as_decimal(said.quantity) if said.HasField("quantity") else None
    assert (said.venue_order_id, stated) == ("2", whole)


def test_a_stop_cancels_the_order_that_works_while_a_fill_of_the_one_before_is_owed() -> None:
    rig = Keyed(Recorder("broker"))
    rig.fake.statuses = {**rig.fake.statuses, "replaced": connectivity.REPLACED}
    placed_rig(rig)
    rig.away[PLC] = refused(*OVERLOADED)
    rig.fake.fill("1", "4", "230")
    run(rig.poll())
    old = rig.fake.held["1"]
    rig.fake.held["1"] = replace(old, status="replaced", replaced_by="2")
    rig.fake.held["2"] = VenueOrder("2", "", "open", symbol="AAPL", side="buy",
                                    replaces="1", quantity=Decimal(6))  # fmt: skip
    run(rig.poll())
    run(rig.instruct(STOP))
    assert cancels(rig) == ["2"] and ended(rig) == 0
    # The one replaced is listed no more: its fill is sent again all the same.
    del rig.fake.held["1"]
    run(rig.poll(2))
    assert ended(rig) == 0
    rig.away.clear()
    run(rig.poll(2))
    booked = [as_decimal(e.quantity) for e in rig.executions]
    assert booked == [Decimal(4)] and ended(rig) == 1 and not rig.trader.shown.error


def test_a_new_process_books_the_fill_of_an_order_whose_replacement_the_book_refused() -> None:
    """Of three orders the book names the first and the last: what it refused
    for good is not in it, nor the fill of the second."""
    rig = Keyed(Recorder("broker"))
    rig.fake.statuses = {**rig.fake.statuses, "replaced": connectivity.REPLACED}
    placed_rig(rig)
    first = replace(rig.fake.held["1"], status="replaced", replaced_by="2")
    rig.fake.held["2"] = VenueOrder("2", "", "open", symbol="AAPL", side="buy",
                                    replaces="1", quantity=Decimal(10))  # fmt: skip
    rig.fake.fill("2", "4", "230")
    second = replace(rig.fake.held["2"], status="replaced", replaced_by="3")
    third = VenueOrder("3", "", "open", symbol="AAPL", side="buy", replaces="2",
                       quantity=Decimal(6))  # fmt: skip
    rig.fake.held.update({"1": first, "2": second, "3": third})
    held = rig.orders[0].placements[0]
    held.venue_order_id, held.status.state = "3", ops.PLACEMENT_STATE_WORKING
    held.venue_order_ids.extend(["1", "3"])
    restarted(rig)
    run(rig.poll(2))
    assert [(e.venue_order_id, as_decimal(e.quantity)) for e in rig.executions] == [("2", 4)]


@pytest.mark.parametrize("status", ["suspended", "done"])
def test_a_new_process_takes_up_an_order_suspended_or_done_for_the_day(status: str) -> None:
    """Its fills on another day are booked, and a stop cancels it. Suspended
    is a condition of a placement that works."""
    rig = Keyed(Recorder("broker"))
    rig.fake.statuses = {**rig.fake.statuses, "suspended": connectivity.SUSPENDED,
                         "done": connectivity.DONE_FOR_DAY}  # fmt: skip
    placed_rig(rig)
    rig.fake.held["1"] = replace(rig.fake.held["1"], status=status)
    run(rig.poll())
    held = rig.orders[0].placements[0]
    held.venue_order_id, held.status.state = "1", ops.PLACEMENT_STATE_WORKING
    if status == "done":
        held.status.state = ops.PLACEMENT_STATE_DONE_FOR_DAY
    else:
        held.status.conditions.add(condition=ops.PLACEMENT_CONDITION_SUSPENDED)
    restarted(rig)
    rig.fake.fill("1", "4", "230")
    run(rig.poll())
    run(rig.instruct(STOP))
    booked = [as_decimal(e.quantity) for e in rig.executions]
    assert booked == [Decimal(4)] and cancels(rig) == ["1"]


def test_an_outcomes_resolving_refused_for_good_is_named_past_the_orders_rejection() -> None:
    """The book keeps the placement's quantity committed while it holds its
    outcome unknown, a rejection of it or not."""
    rig = Keyed(Recorder("broker"))
    rig.fake.statuses = {**rig.fake.statuses, "rejected": connectivity.REJECTED}
    placed_rig(rig)
    rig.fake.held["1"] = replace(rig.fake.held["1"], status="odd")
    run(rig.poll())

    def event(asked: Any) -> Any:
        if asked.event == ops.PLACEMENT_EVENT_OUTCOME_RESOLVED:
            raise refused(grpc.StatusCode.ABORTED, sidecar_pb2.REFUSAL_REASON_ORDER_STATE)
        return ops.ReportPlacementResult()

    rig.recorder.answer("ReportPlacement", event)
    rig.fake.held["1"] = replace(rig.fake.held["1"], status="rejected")
    run(rig.poll())
    held = rig.orders[0].placements[0]
    held.status.state = ops.PLACEMENT_STATE_REJECTED
    held.status.conditions.add(condition=ops.PLACEMENT_CONDITION_OUTCOME_UNKNOWN)
    run(rig.hear(held))
    run(rig.poll(2))
    assert PLC in rig.trader.shown.error and "ORDER_STATE" in rig.trader.shown.error
    # And by a process started since, which saw none of it refused.
    rig.trader = rig.make()
    run(rig.trader.start())
    run(rig.poll(2))
    assert PLC in rig.trader.shown.error and "unknown" in rig.trader.shown.error
    del held.status.conditions[:]
    run(rig.hear(held))
    run(rig.poll())
    assert not rig.trader.shown.error


def test_a_standing_status_is_said_once_until_it_changes() -> None:
    rig = slow()
    rig.recorder.answer("ReportPlacement", _raising(refused(*OVERLOADED)))
    for status in ("suspended", "open", "suspended"):
        rig.fake.held["1"] = replace(rig.fake.held["1"], status=status)
        run(rig.poll(10))
    said = told(rig)
    run(rig.poll(2))
    assert said == ["SUSPENDED", "SUSPENDED"]


def test_a_request_refused_for_good_does_not_hold_back_the_end() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    rig.recorder.answer("RequestPlacementChange", _raising(refused(*CLAIMED)))
    run(rig.instruct(STOP))
    polled(rig, 15)
    assert ended(rig) == 1 and PLC in rig.trader.shown.error


def test_an_outage_of_any_length_loses_no_fill() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    said = told(rig)
    rig.away[PLC] = refused(OUTAGE)
    states(rig.fake, "1", "5", "230", status="canceled")
    polled(rig, 15)
    assert stood(rig) == [] and said == [] and PLC in rig.trader.shown.error
    rig.away.clear()
    polled(rig, 2)
    assert stood(rig) == [("5", "230")] and said == ["CANCELLED"]
    assert not rig.trader.shown.error


@pytest.mark.parametrize("status", [OUTAGE, grpc.StatusCode.RESOURCE_EXHAUSTED,
                                    grpc.StatusCode.PERMISSION_DENIED])  # fmt: skip
def test_an_outage_of_any_length_drops_no_fact(status: Any) -> None:
    """The stop's request and the end behind it, neither answered: a failure
    with no code is no answer, and is never counted."""
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    for row in ("RequestPlacementChange", "ReportPlacement"):
        rig.recorder.answer(row, _raising(refused(status)))
    run(rig.instruct(STOP))
    polled(rig, 15)
    asked = rig.recorder.on("RequestPlacementChange")
    assert len({a.idempotency_key for a in asked}) == 1 and PLC in rig.trader.shown.error
    said = told(rig)
    polled(rig, 1)
    assert said == ["request", "CANCELLED"] and not rig.trader.shown.error


def test_a_fill_refused_for_long_steps_behind_its_orders_end_and_is_still_sent() -> None:
    """However often the book refuses the fill, the end is not told before it:
    an end frees the placement's open quantity in the book, what the venue
    filled too, to be placed again. The page gives the book's code."""
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    said = told(rig)
    rig.away[PLC] = refused(*CLAIMED)
    states(rig.fake, "1", "5", "230", status="partially_filled")
    run(rig.poll())
    states(rig.fake, "1", "8", "230", status="canceled")
    polled(rig, 25)
    assert said == [], "the end waits for the fill"
    rig.fake.held.clear()
    polled(rig, 3)
    assert said == [] and PLC in rig.trader.shown.error
    assert "REFUSAL_REASON_CLAIMED" in rig.trader.shown.error
    rig.away.clear()
    polled(rig, 3)
    assert stood(rig) == [("5", "230"), ("3", "230")]
    assert said == ["CANCELLED"] and not rig.trader.shown.error


def test_a_bust_refused_for_long_holds_back_its_orders_end() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    said = told(rig)
    states(rig.fake, "1", "5", "230", status="partially_filled")
    run(rig.poll())
    rig.away[PLC] = refused(*CLAIMED)
    states(rig.fake, "1", "0", "230", status="canceled")
    polled(rig, 25)
    assert said == [] and "REFUSAL_REASON_CLAIMED" in rig.trader.shown.error
    rig.away.clear()
    polled(rig, 2)
    assert stood(rig) == [] and said == ["CANCELLED"] and not rig.trader.shown.error


def test_a_fill_behind_its_orders_end_is_found_by_a_new_process(tmp_path: Path) -> None:
    rig = Keyed(Recorder("broker"), sent=Sent(tmp_path / "sent.json"))
    placed_rig(rig)
    rig.away[PLC] = refused(*CLAIMED)
    states(rig.fake, "1", "5", "230", status="canceled")
    polled(rig, 12)
    assert ended(rig) == 0
    rig.holds(rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1"))
    rig.away.clear()
    rig.sent = Sent(tmp_path / "sent.json")
    restarted(rig)
    run(rig.poll(2))
    assert stood(rig) == [("5", "230")] and ended(rig) == 1
    assert not rig.trader.shown.error


def test_a_fill_the_book_will_never_record_holds_back_its_orders_end_and_is_named() -> None:
    """A known gap: the placement works on in the book, and no act of a
    person's ends it there."""
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    said = told(rig)
    rig.away[PLC] = refused(
        grpc.StatusCode.ABORTED, sidecar_pb2.REFUSAL_REASON_EXECUTION_ID_SOURCE_CHANGED
    )
    states(rig.fake, "1", "5", "230", status="canceled")
    polled(rig, 25)
    assert said == [] and PLC in rig.trader.shown.error
    assert "REFUSAL_REASON_EXECUTION_ID_SOURCE_CHANGED" in rig.trader.shown.error


@pytest.mark.xfail(strict=True, reason="REJECTED names no change: a design question")
def test_an_order_rejected_with_a_change_open_is_rejected_in_the_book() -> None:
    """The book takes the first rejection of a working placement for the
    venue's refusal of the change last asked for (seed 1741)."""
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    held = rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1")
    held = testing.asking(held, REPLACE, limit_price=testing.money("231"))
    rig.holds(held)
    left = [ops.PLACEMENT_STATE_REJECTED, ops.PLACEMENT_STATE_WORKING]

    def answered(_: Any) -> Any:
        now = ops.Placement()
        now.CopyFrom(held)
        now.status.state = left.pop()  # type: ignore[assignment]
        return ops.ReportPlacementResult(placement=now)

    def lost(*_: Any) -> Any:
        raise VenueUnanswered("timed out", "")

    rig.fake.replace = lost  # type: ignore[method-assign]
    run(rig.hear(held))
    rig.recorder.answer("ReportPlacement", answered)
    states(rig.fake, "1", "0", "230", status="rejected")
    polled(rig, 3)
    sent = [e for e in rig.recorder.on("ReportPlacement") if e.rejection_reason]
    assert left == [] and len({e.idempotency_key for e in sent}) == 2


def test_a_replacement_rejected_leaves_the_replaced_orders_fills_to_book() -> None:
    """Seed 2813: the new order filled nothing, the one it replaced did."""
    rig = slow()
    rig.fake.statuses["replaced"] = connectivity.REPLACED
    said = told(rig)
    works = rig.fake.held["1"]
    rig.fake.held["2"] = replace(works, order_id="2", replaces="1", client_order_id="")
    rig.fake.held["1"] = replace(works, status="replaced", replaced_by="2")
    run(rig.poll())
    rig.away[PLC] = refused(OUTAGE)
    states(rig.fake, "1", "6", "230")
    states(rig.fake, "2", "0", "230", status="rejected")
    polled(rig, 2)
    rig.away.clear()
    polled(rig, 2)
    assert stood(rig) == [("6", "230")] and said[-1] == "REJECTED"


def test_an_order_filled_then_taken_back_and_rejected_has_its_end_told() -> None:
    """Seed 3117; and seed 7656, the fill taken back whole: its bust first."""
    for left in ("5", "0"):
        rig = Keyed(Recorder("broker"))
        placed_rig(rig)
        said = told(rig)
        states(rig.fake, "1", "10", "230", status="filled")
        run(rig.poll())
        states(rig.fake, "1", left, "230", status="rejected")
        polled(rig, 2)
        assert stood(rig) == ([(left, "230")] if left != "0" else []), left
        assert said == ["REJECTED"], left


def test_a_change_refused_is_not_said_once_the_book_holds_none_open() -> None:
    """Seed 14603: a replace taken and never answered, and a second the venue
    would refuse. The first's report closes both in the book, where the
    second's refusal would be the placement's own rejection while the order
    works: it is not sent."""
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    held = rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1")
    first = testing.asking(held, REPLACE, limit_price=testing.money("231"))
    both = testing.asking(first, REPLACE, "CRQ-2", limit_price=testing.money("232"))
    rig.holds(first)
    failed = [VenueRefused("422", "refused", ""), VenueUnanswered("timed out", "")]

    def fails(code: str, order: Any, order_id: str, change: Any) -> Any:
        rig.fake.held["1"] = replace(rig.fake.held["1"], limit=Decimal(231))
        raise failed.pop()

    rig.fake.replace = fails  # type: ignore[method-assign]
    said = told(rig)
    run(rig.hear(first))
    rig.holds(both)
    run(rig.hear(both))
    assert not said and "CRQ-2 is not sent yet" in rig.trader.shown.error
    run(rig.poll())
    for request in both.change_requests:
        request.outcome = ops.CHANGE_REQUEST_OUTCOME_APPLIED
    rig.holds(both)
    run(rig.poll())
    assert said == ["REPLACED"] and len(failed) == 1
    assert "CRQ-2 was not sent" in rig.trader.shown.error


def test_an_end_the_book_keeps_unplaced_is_sent_again() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    left = [ops.ReportPlacementResult(unplaced=ops.UnplacedFact()) for _ in range(2)]
    rig.recorder.answer(
        "ReportPlacement", lambda _: left.pop() if left else ops.ReportPlacementResult()
    )
    states(rig.fake, "1", "0", "230", status="canceled")
    run(rig.poll())
    assert PLC in rig.trader.shown.error
    run(rig.poll(3))
    assert ended(rig) == 3 and not rig.trader.shown.error


# ── A trading stop, a standing state ──────────────────────────────────────


def replacing(rig: Any) -> Any:
    held = rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1")
    held = testing.asking(held, REPLACE, limit_price=testing.money("231"))
    rig.holds(held)
    return rig.hear(held)


def test_a_stop_heard_while_an_order_is_replaced_cancels_the_new_one() -> None:
    rig = slow("replace")

    async def held() -> None:
        change = asyncio.ensure_future(replacing(rig))
        await until(lambda: ("replace", "1") in rig.fake.asked)
        await rig.instruct(STOP)
        rig.fake.reply.set()
        await change

    run(held())
    assert cancels(rig) == ["1", "2"]


def test_a_replace_asked_for_under_a_stop_waits_for_its_end() -> None:
    rig = slow()

    def refusing(code: str, order_id: str) -> str:
        raise VenueRefused("422", "too late", "")

    rig.fake.cancel = refusing
    run(rig.instruct(STOP))
    run(replacing(rig))
    run(rig.poll())
    assert ("replace", "1") not in rig.fake.asked
    run(rig.instruct(ACTIVE))
    run(rig.poll())
    assert ("replace", "1") in rig.fake.asked


def test_no_delivery_waits_for_a_poll() -> None:
    """Through the one stream, a delivery at a time: a fill's, then a stop, a
    second and its lift, while a poll holds the Trader."""
    rig = outside_rig("2")
    placed_rig(rig)
    oid = next(o for o in rig.fake.held if o != "90")
    hearing = _Hearing(rig.trader.plugin, [rig.trader])
    fill = ops.Execution(venue_order_id="90", state=ops.EXECUTION_STATE_MATCHED,
                         placement_id=AFTER_ACCEPT)  # fmt: skip
    deliveries: list[tuple[str, Any]] = [
        ("ExecutionRecorded", ops.ExecutionRecordedEvent(execution=fill)),
        ("PlacementChanged", ops.PlacementChangedEvent(placement=rig.placement(TWO))),
        *(
            ("TradingInstructionChanged", ops.TradingInstructionChangedEvent(instruction=i))
            for i in (instruction(), instruction(account="ACC-other"), instruction(ACTIVE))
        ),
    ]

    async def held() -> None:
        async with rig.trader._lock:
            for row, message in deliveries:
                await asyncio.wait_for(hearing.handler(row)(heard(message)), 2)
            assert cancels(rig) == [oid]

    run(held())


@pytest.mark.parametrize("how", ["refused", "unanswered", "raising"])
def test_a_stop_cancels_an_order_whose_asked_for_cancel_failed(how: str) -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    failed = {
        "refused": VenueRefused("422", "too soon", ""),
        "unanswered": VenueUnanswered("timed out", ""),
        "raising": RuntimeError("the adapter"),
    }
    taken, left = rig.fake.cancel, [failed[how]]

    def cancel(code: str, order_id: str) -> str:
        if left:
            rig.fake.asked.append(("cancel", order_id))
            raise left.pop()
        return taken(code, order_id)

    rig.fake.cancel = cancel  # type: ignore[method-assign]
    held = rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1")
    rig.holds(held)
    run(rig.hear(testing.asking(held, CANCEL)))
    run(rig.instruct(STOP))
    assert cancels(rig) == ["1", "1"]


@pytest.mark.parametrize("by", ["a stop", "the ems"])
def test_an_order_that_works_on_after_its_cancel_was_taken_is_named(by: str) -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    cancel = rig.fake.cancel

    def taken(code: str, order_id: str) -> str:
        rig.fake.asked.append(("cancel", order_id))
        return ""

    rig.fake.cancel = taken  # type: ignore[method-assign]
    if by == "a stop":
        run(rig.instruct(STOP))
    else:
        held = rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1")
        rig.holds(held)
        run(rig.hear(testing.asking(held, CANCEL)))
    run(rig.poll(CANCEL_POLLS - 1))
    assert not rig.trader.shown.error, "given time to carry it out"
    run(rig.poll(2))
    assert PLC in rig.trader.shown.error and "still works" in rig.trader.shown.error
    assert cancels(rig) == ["1"]
    cancel("", "1")
    run(rig.poll())
    assert not rig.trader.shown.error


def test_only_a_read_that_shows_the_order_working_counts_after_its_cancel() -> None:
    """A read that fails, one behind what was read before, and a status not
    mapped show nothing of the cancel."""
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    rig.fake.cancel = lambda code, order_id: ""  # type: ignore[method-assign]
    run(rig.instruct(STOP))
    orders, works = rig.fake.orders, rig.fake.held["1"]

    def unread(code: str) -> Any:
        raise VenueUnanswered("timed out", "")

    rig.fake.orders = unread  # type: ignore[method-assign]
    run(rig.poll(CANCEL_POLLS))
    rig.fake.orders = orders  # type: ignore[method-assign]
    run(rig.poll())
    behind = replace(works, updated_at=testing.NOW - timedelta(seconds=9))
    for shown in (behind, replace(works, status="odd")):
        rig.fake.held["1"] = shown
        run(rig.poll(CANCEL_POLLS))
    assert "still works" not in rig.trader.shown.error
    rig.fake.held["1"] = works
    run(rig.poll(CANCEL_POLLS - 1))
    assert "still works 15 seconds after" in rig.trader.shown.error
    rig.trader.poll_seconds = lambda: 60.0
    run(rig.poll())
    assert "still works 180 seconds after" in rig.trader.shown.error


@pytest.mark.parametrize("how", [VenueUnanswered("timed out", ""), RuntimeError("the adapter")])
@pytest.mark.parametrize("then", ["taken", "refused"])
def test_a_cancel_asked_for_and_not_answered_is_named_and_asked_again(
    how: Exception, then: str
) -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    taken = rig.fake.cancel
    answers = [how, how, *([VenueRefused("422", "too late", "")] if then == "refused" else [])]

    def cancel(code: str, order_id: str) -> str:
        if answers:
            rig.fake.asked.append(("cancel", order_id))
            raise answers.pop(0)
        return taken(code, order_id)

    rig.fake.cancel = cancel  # type: ignore[method-assign]
    held = rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1")
    held = testing.asking(held, CANCEL)
    rig.holds(held)
    for asked in (["1"], ["1", "1"]):
        run(rig.hear(held) if len(asked) == 1 else rig.poll())
        assert cancels(rig) == asked
        assert PLC in rig.trader.shown.error and str(how) in rig.trader.shown.error
    run(rig.poll(3))
    assert cancels(rig) == ["1", "1", "1"] and not rig.trader.shown.error
    refusals = [
        p for p in rig.recorder.on("ReportPlacement") if p.event == ops.PLACEMENT_EVENT_REJECTED
    ]
    assert len(refusals) == (then == "refused")


def test_a_replace_that_raises_is_not_known_named_and_leaves_the_stop_in_force() -> None:
    rig = slow()

    def raising(*_: Any) -> Any:
        rig.fake.asked.append(("replace", "1"))
        raise RuntimeError("the adapter")

    rig.fake.replace = raising
    run(replacing(rig))
    assert PLC in rig.trader.shown.error and "the adapter" in rig.trader.shown.error
    run(rig.poll(2))
    assert rig.fake.asked.count(("replace", "1")) == 1, "never sent again"
    run(rig.instruct(STOP))
    assert cancels(rig) == ["1"]
    run(rig.poll())
    assert ended(rig) == 1 and not rig.trader.shown.error


def test_a_replace_that_raised_and_was_taken_is_followed() -> None:
    rig = slow()

    def raising(code: str, order: Any, order_id: str, change: Any) -> Any:
        works = rig.fake.held[order_id]
        rig.fake.held["2"] = replace(works, order_id="2", replaces="1", client_order_id="")
        rig.fake.held["1"] = replace(works, status="replaced", replaced_by="2")
        raise RuntimeError("the adapter")

    takes = rig.fake.cancel

    async def cancel(code: str, order_id: str) -> str:
        if rig.fake.held[order_id].status == "replaced":
            rig.fake.asked.append(("cancel", order_id))
            raise VenueRefused("422", "it was replaced", "")
        return str(await takes(code, order_id))

    rig.fake.replace, rig.fake.cancel = raising, cancel
    rig.fake.statuses["replaced"] = connectivity.REPLACED
    said = told(rig)
    run(replacing(rig))
    run(rig.instruct(STOP))
    run(rig.poll(2))
    assert "2" in cancels(rig) and "REPLACED" in said
    assert not rig.trader.shown.error


def test_an_accept_that_raises_is_not_known_named_and_leaves_the_stop_in_force(
    tmp_path: Path,
) -> None:
    async def go() -> None:
        rig = _rfq_rig(tmp_path / "sent.json")
        venue: Any = rig.venue
        accepts, asked = venue.accept_quote, list[str]()
        made = VenueOrder("V-RFQ-1", PLC, "open", placed_at=testing.NOW)

        def raising(*args: Any) -> Any:
            accepts(*args)
            raise RuntimeError("the adapter")

        venue.accept_quote = raising
        venue.cancel = lambda code, order_id: asked.append(order_id) or ""
        held = rig.placement(placement_type=ops.PLACEMENT_TYPE_RFQ)
        rig.holds(held, order_type=ops.ORDER_TYPE_REQUEST_FOR_QUOTE)
        await rig.hear(held)
        await rig.hear(_picked(held))
        await rig.poll()
        assert PLC in rig.trader.shown.error and "the adapter" in rig.trader.shown.error
        venue.orders = lambda code: ([made], "rfq/orders")
        await rig.instruct(STOP)
        await rig.poll(2)
        assert asked == ["V-RFQ-1"] and venue.accepted == ["Q-B"]
        assert not rig.trader.shown.error

    run(go())


def test_a_send_that_raises_is_looked_for_and_held_to_the_stop() -> None:
    rig = Keyed(Recorder("broker"))
    sends = rig.fake.place

    def raising(code: str, asked: Any) -> Any:
        sends(code, asked)
        raise RuntimeError("the adapter")

    rig.fake.place = raising  # type: ignore[method-assign]
    placed_rig(rig)
    assert PLC in rig.trader.shown.error and rig.trader.working[PLC].unanswered
    run(rig.instruct(STOP))
    run(rig.poll(2))
    assert rig.fake.asked == [("place", PLC), ("cancel", "1")]
    assert not rig.trader.shown.error


def test_a_second_cancel_is_sent_after_the_venue_refused_the_first() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)

    def refusing(code: str, order_id: str) -> str:
        raise VenueRefused("422", "too soon", "")

    rig.fake.cancel = refusing  # type: ignore[method-assign]
    held = rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1")
    rig.holds(held)
    run(rig.hear(testing.asking(held, CANCEL, "CRQ-1")))
    del rig.fake.cancel
    run(rig.hear(testing.asking(held, CANCEL, "CRQ-2")))
    assert cancels(rig) == ["1"]


def test_a_stop_heard_during_the_start_holds_what_the_start_finds() -> None:
    rig = Keyed(Recorder("broker"))
    rig.holds(rig.placement())
    rig.trader.started.clear()

    async def starting() -> None:
        stop = ops.TradingInstructionChangedEvent(instruction=instruction())
        await rig.trader.on_trading_instruction_changed(heard(stop))
        await rig.trader.start()
        await rig.trader.poll()

    run(starting())
    assert not rig.fake.asked and PLC in rig.trader.held


def test_a_stop_set_before_the_stream_opened_is_read_once_it_is() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    hearing = _Hearing(rig.trader.plugin, [rig.trader])
    listed = [
        ops.ListTradingInstructionsResult(next_cursor="more"),
        ops.ListTradingInstructionsResult(instructions=[instruction(at=5)]),
    ]
    rig.recorder.answer("ListTradingInstructions", lambda a: listed[bool(a.cursor)])
    hearing.opened()
    run(rig.poll())
    assert cancels(rig) == ["1"]


def test_an_older_read_does_not_undo_an_instruction_heard() -> None:
    rig = Keyed(Recorder("broker"))
    rig.trader._hold(instruction(at=7))
    rig.trader._hold(instruction(ACTIVE, at=9))
    rig.trader._hold(instruction(at=7))
    assert rig.trader.in_force(testing.ACCOUNT) is None


def test_an_order_the_venue_does_not_list_is_asked_about_again() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)

    def lost(code: str, order_id: str) -> str:
        rig.fake.asked.append(("cancel", order_id))
        raise VenueUnanswered("timed out", "")

    rig.fake.cancel = lost  # type: ignore[method-assign]
    run(rig.instruct(STOP))
    rig.fake.orders = lambda code: ([], "")  # type: ignore[method-assign]
    run(rig.poll(2))
    assert len(cancels(rig)) >= 3


def test_no_quote_is_accepted_under_a_stop(tmp_path: Path) -> None:
    async def go() -> None:
        rig = _rfq_rig(tmp_path / "sent.json")
        held = rig.placement(placement_type=ops.PLACEMENT_TYPE_RFQ)
        rig.holds(held, order_type=ops.ORDER_TYPE_REQUEST_FOR_QUOTE)
        await rig.hear(held)
        await rig.instruct(STOP)
        picked = _picked(held)
        rig.holds(picked, order_type=ops.ORDER_TYPE_REQUEST_FOR_QUOTE)
        await rig.hear(picked)
        await rig.poll()
        assert rig.venue.accepted == []
        await rig.instruct(ACTIVE)
        await rig.poll()
        assert rig.venue.accepted == ["Q-B"]

    run(go())


def test_a_placement_held_is_sent_though_the_read_at_the_lift_failed() -> None:
    rig = Keyed(Recorder("broker"))
    run(rig.instruct(STOP))
    placed_rig(rig)
    rig.recorder.answer("ListOrders", _raising(refused(*OVERLOADED)))
    with contextlib.suppress(MeridianError):
        run(rig.instruct(ACTIVE))
    rig.recorder.answer("ListOrders", rig._listed)
    run(rig.poll(2))
    assert ("place", PLC) in rig.fake.asked


def test_an_accept_heard_as_its_fill_is_under_an_accounts_stop() -> None:
    rig = outside_rig()
    states(rig.fake, "90", "5", "230")
    run(rig.poll())
    for each in rig.executions:
        each.placement_id, each.account_id = AFTER_ACCEPT, testing.ACCOUNT
        each.state = ops.EXECUTION_STATE_MATCHED
    stop = instruction(account=testing.ACCOUNT)
    run(rig.trader.on_trading_instruction_changed(
        heard(ops.TradingInstructionChangedEvent(instruction=stop))
    ))  # fmt: skip
    fill = ops.ExecutionRecordedEvent(execution=rig.executions[0])
    run(rig.trader.on_execution_recorded(heard(fill)))
    run(rig.poll())
    assert cancels(rig) == ["90"]


@pytest.mark.parametrize("again", [False, True], ids=["", "restarted"])
def test_an_outside_order_read_as_ended_is_not_cancelled_under_a_stop(again: bool) -> None:
    rig = outside_rig()
    states(rig.fake, "90", "5", "230", status="canceled")
    run(rig.poll())
    del rig.fake.held["90"]
    if again:
        kept = {k: Originated.of(o.held()) for k, o in rig.watched.orders.items()}
        rig.watched.orders = kept
        rig.trader = rig.make()
    run(rig.instruct(STOP))
    for each in rig.executions:
        each.placement_id = AFTER_ACCEPT
    held = rig.placement(AFTER_ACCEPT, state=ops.PLACEMENT_STATE_FILLED, venue_order_id="90")
    rig.holds(held)
    run(rig.hear(held))
    run(rig.poll(2))
    assert AFTER_ACCEPT in rig.trader.working
    assert (cancels(rig), rig.trader.shown.error) == ([], "")


def test_a_delivery_not_taken_up_is_found_again_from_the_book() -> None:
    rig = Keyed(Recorder("broker"))
    held = rig.placement()
    rig.holds(held)

    async def stopping() -> None:
        async with rig.trader._lock:
            await asyncio.wait_for(rig.hear(held), 2)
        await rig.trader.on_stop()
        assert not rig.fake.asked
        await rig.trader.start()
        await rig.trader.poll()

    run(stopping())
    assert rig.fake.asked == [("place", PLC)]


def test_a_running_trader_takes_up_a_delivery_without_waiting_for_a_poll() -> None:
    rig = Keyed(Recorder("broker"))
    rig.trader.poll_seconds = 60.0
    held = rig.placement()

    async def running() -> None:
        work = asyncio.ensure_future(rig.trader.run())
        await until(lambda: rig.trader.shown.last_poll is not None)
        rig.holds(held)
        await rig.hear(held)
        await until(lambda: rig.fake.asked == [("place", PLC)])
        work.cancel()

    run(running())


# ── Nothing fails unseen ──────────────────────────────────────────────────


def test_an_event_the_book_refuses_for_good_stays_named() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    rig.recorder.answer(
        "ReportPlacement", _raising(CallFailed("ReportPlacement", "invalid", "malformed"))
    )
    states(rig.fake, "1", "0", "230", status="canceled")
    polled(rig, 3)
    assert PLC in rig.trader.shown.error and "malformed" in rig.trader.shown.error


def test_a_placement_that_cannot_be_sent_is_named() -> None:
    rig = Keyed(Recorder("broker"))
    run(rig.poll())
    rig.recorder.answer("ResolveInstrument", _raising(refused(*OVERLOADED)))
    with contextlib.suppress(MeridianError):
        placed_rig(rig)
    polled(rig, 2)
    assert not rig.fake.asked and PLC in rig.trader.shown.error


def test_a_quote_the_book_was_not_told_of_is_named(tmp_path: Path) -> None:
    async def go() -> None:
        rig = _rfq_rig(tmp_path / "sent.json")
        rig.recorder.answer("ReportPlacementQuote", _raising(refused(*OVERLOADED)))
        held = rig.placement(placement_type=ops.PLACEMENT_TYPE_RFQ)
        rig.holds(held, order_type=ops.ORDER_TYPE_REQUEST_FOR_QUOTE)
        with contextlib.suppress(MeridianError):
            await rig.hear(held)
        await rig.poll()
        assert held.placement_id in rig.trader.shown.error

    run(go())


def test_what_fails_is_named_to_a_few_and_counted_past_them() -> None:
    rig = Keyed(Recorder("broker"))
    for n in range(1, 30):
        rig.trader._name("an act", f"PLC-{n:02}", "it failed")
    assert "26 more" in rig.trader._said_unseen() and len(rig.trader._said_unseen()) < 400


def test_an_accept_of_a_fill_entered_by_hand_is_taken_up() -> None:
    rig = outside_rig()
    states(rig.fake, "90", "5", "230")
    run(rig.poll())
    by_hand = ops.Execution(
        execution_id="EXE-HAND", placement_id=AFTER_ACCEPT, venue_order_id="90",
        quantity=testing.decimal("1"), price=testing.money("230"),
        kind=ops.EXECUTION_KIND_MANUAL,
        source=ops.EXECUTION_SOURCE_PRIMARY,
    )  # fmt: skip
    mine, rig.executions = rig.executions, [by_hand]
    held = rig.placement(AFTER_ACCEPT, state=ops.PLACEMENT_STATE_FILLED, venue_order_id="90")
    rig.holds(held)
    run(rig.hear(held))
    rig.executions += mine
    states(rig.fake, "90", "8", "230")
    run(rig.poll(12))
    on = [e for e in rig.recorder.on("ReportExecution") if e.placement_id == AFTER_ACCEPT]
    assert [as_decimal(e.quantity) for e in on] == [Decimal(3)]
    assert not rig.trader.shown.error
