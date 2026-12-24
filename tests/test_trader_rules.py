"""Four rules the connectivity `Trader` keeps, each with the cases that broke
it: an inferred price, what the book is told and in what order, a trading stop
as a standing state, and nothing failing unseen."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from meridian.plugin.v1 import operations_pb2 as ops
from meridian.suites import Recorder
from test_fills_read_from_the_book import (
    PLC,
    Keyed,
    placed_rig,
)
from test_trader_after_failures import (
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
