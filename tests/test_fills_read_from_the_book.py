"""A fill's derivation reads the book: what the placement holds filled, its
fills and their place, read whole, page by page, just before deriving; a
fill whose report raised is read again from the book, never derived anew;
the request for one fill is the same however often it is sent.

- A restart, or a placement taken up after it, reads the placement's
  executions whole, never one page's: a fill the book holds is not derived
  again however many orders the scope holds.
- A fill's place counts the executions this sender holds on the placement,
  not a person's.
- After a restart a bust takes back the fill the book holds.
- The book's filled counts a correction or a finality move as the book
  does: the latest of each chain, never none of it.
- A reply lost on a fill is followed by a read of the book: the fill it
  recorded is not derived again when the order changes, nor answered a
  conflict when it does not. A fill sent again before the book shows it is
  the same request. A streamed fill and the same fill read by a poll derive
  one ID.
- An adopted placement, and a package's fill, state the first source the
  book holds for the placement (one stated none is the venue's).
- A time the venue states in nanoseconds keeps them.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest

from meridian import CallFailed, CommandRefused
from meridian._execution_id import derived
from meridian.helpers import packages
from meridian.operations import Money, as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import connectivity
from meridian.roles.connectivity import Fill, Originated, VenueOrder, testing
from meridian.roles.connectivity._trader import _ns
from meridian.suites import Recorder
from meridian.v1 import sidecar_pb2
from test_connectivity_trader import Rig, placed, run

NOW_NS = int(testing.NOW.timestamp()) * 1_000_000_000
PLC = "PLC-01JAE00000000000000000001"


def held_fill(eid: str, quantity: str, venue_id: str, **more: Any) -> ops.Execution:
    return ops.Execution(
        execution_id=eid,
        placement_id=PLC,
        venue_order_id="1",
        venue_execution_id=venue_id,
        quantity=testing.decimal(quantity),
        **{"kind": ops.EXECUTION_KIND_VENUE_REPORTED, **more},
    )


def working(rig: Rig, filled: str, *executions: ops.Execution) -> None:
    """Venue order 1 working, `filled` of 10 filled; the book holding the
    placement working and `executions` on it."""
    rig.fake.held["1"] = VenueOrder("1", PLC, "partially_filled", symbol="AAPL", side="buy",
                                    quantity=Decimal(10), filled=Decimal(filled),
                                    average=Decimal(230), updated_at=testing.NOW)  # fmt: skip
    rig.executions = list(executions)
    rig.holds(rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1"))


def in_book(rig: Rig) -> Decimal:
    return connectivity.filled_in_book(PLC, rig.executions)


# ── The placement's executions read whole ─────────────────────────────────


def test_a_restart_reading_a_paged_book_derives_no_fill_it_holds() -> None:
    recorder = Recorder("broker")
    rig = Rig(recorder)
    rig.page_size = 1
    working(rig, "5", held_fill("EXE-FIRST", "5", "T-1"))
    run(rig.trader.start())
    run(rig.poll())
    assert recorder.on("ReportExecution") == []


def test_a_placement_taken_up_after_start_derives_no_fill_the_book_holds() -> None:
    recorder = Recorder("broker")
    rig = Rig(recorder)
    run(rig.trader.start())
    working(rig, "5", held_fill("EXE-FIRST", "5", "T-1"))
    run(rig.hear(rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1")))
    run(rig.poll())
    assert recorder.on("ReportExecution") == []


# ── The place counts this sender's executions ─────────────────────────────


def test_a_fills_place_counts_this_senders_executions_alone() -> None:
    recorder = Recorder("broker")
    rig = Rig(recorder)
    manual = held_fill("EXE-HAND", "2", "", kind=ops.EXECUTION_KIND_MANUAL)
    working(rig, "4", manual, held_fill("EXE-FIRST", "4", "T-1"))
    run(rig.trader.start())
    rig.fake.fill("1", "10", "230")
    run(rig.poll())
    (sent,) = recorder.on("ReportExecution")
    assert sent.venue_execution_id == derived(
        "1", index=2, trade_time_ns=NOW_NS, price="230", quantity="6"
    )


# ── After a restart a bust takes back the fill the book holds ─────────────


def test_after_a_restart_a_bust_takes_back_the_fill_the_book_holds() -> None:
    recorder = Recorder("broker")
    rig = Rig(recorder)
    working(rig, "5", held_fill("EXE-FIRST", "5", "T-1", trade_date="2026-09-29"))
    run(rig.trader.start())
    rig.fake.held["1"] = replace(rig.fake.held["1"], filled=Decimal(3), last_fill=None)
    run(rig.poll())
    busts = [s for s in recorder.on("ReportExecution") if s.supersedes]
    assert [b.supersedes for b in busts] == ["EXE-FIRST"]
    assert in_book(rig) == Decimal(3)


# ── The book's filled, as the book counts it ──────────────────────────────


@pytest.mark.parametrize(
    ("later", "filled"),
    [("5", Decimal(5)), ("3", Decimal(3)), ("0", Decimal(0))],
    ids=["finality-move", "correction", "bust"],
)
def test_the_books_filled_counts_the_latest_of_each_chain(later: str, filled: Decimal) -> None:
    executions = [
        held_fill("E1", "5", "T-1"),
        held_fill("E2", later, "T-1", supersedes="E1"),
    ]
    assert connectivity.filled_in_book(PLC, executions) == filled


# ── The venue's nanoseconds kept ──────────────────────────────────────────


def test_a_time_stated_in_nanoseconds_keeps_them() -> None:
    at = connectivity.moment("2026-09-29T14:30:00.123456789Z")
    assert at is not None and _ns(at) == NOW_NS + 123_456_789
    assert _ns(connectivity.moment("2026-09-29T14:30:00.5Z")) == NOW_NS + 500_000_000
    assert as_decimal(testing.decimal("1")) == 1
