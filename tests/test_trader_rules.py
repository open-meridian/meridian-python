"""Four rules the connectivity `Trader` keeps, each with the cases that broke
it: an inferred price, what the book is told and in what order, a trading stop
as a standing state, and nothing failing unseen."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import grpc

from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import connectivity
from meridian.roles.connectivity import (
    Sent,
    VenueOrder,
    VenueUnanswered,
)
from meridian.suites import Recorder
from test_connectivity_trader import FakeVenue
from test_fills_read_from_the_book import (
    OVERLOADED,
    PLC,
    Keyed,
    placed_rig,
    polled,
    refused,
)
from test_trader_after_failures import (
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
    """A broker whose reply to a cancel, or a replace, is held."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.reply = asyncio.Event()
        self.hold = ""
        self.new_orders = False
        self.statuses = {**FakeVenue.statuses, "suspended": connectivity.SUSPENDED}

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
        self.held[order_id] = replace(self.held[order_id], status="filled")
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
    rig.recorder.answer(
        "RequestPlacementChange", _raising(refused(grpc.StatusCode.PERMISSION_DENIED))
    )
    run(rig.instruct(STOP))
    polled(rig, 15)
    assert ended(rig) == 1 and PLC in rig.trader.shown.error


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
