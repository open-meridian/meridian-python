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
- An adopted placement counts on from what the accept moved, after a
  restart too: its later fills are not derived again.
- A fill the book refused is dropped, never sent again as it was: the next
  is derived from the book.
- A fill sent and not answered is sent again as it was before another is
  derived, on a placement or none: a read behind the book's writer does not
  have it derived again.
"""

from __future__ import annotations

import asyncio
import contextlib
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
from test_connectivity_trader import FakeVenue, Rig, placed, run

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


# ── A lost reply on a fill, read from the book ────────────────────────────


class Keyed(Rig):
    """A rig whose book checks each fact's key as core does: the same key
    with the same request is the fill it holds, with another a conflict;
    and whose replies can be lost, after recording or before the book
    shows what it recorded."""

    def __init__(self, recorder: Recorder, **kw: Any) -> None:
        super().__init__(recorder, **kw)
        self.keys: dict[str, tuple[bytes, ops.ReportExecutionResult]] = {}
        self.lose = 0
        self.unseen: list[ops.Execution] = []
        self.hide = False
        #: How a lost reply is raised: no answer delivered, by default.
        self.lost: Any = lambda: CallFailed(
            "ReportExecution", "no handler", "the reply was lost"
        )
        recorder.answer("ReportExecution", self._keyed)

    def _keyed(self, params: Any) -> ops.ReportExecutionResult:
        asked = params.SerializeToString(deterministic=True)
        if params.idempotency_key in self.keys:
            before, answered = self.keys[params.idempotency_key]
            if before != asked:
                raise CommandRefused(
                    "ReportExecution",
                    "held with another request",
                    sidecar_pb2.REFUSAL_REASON_IDEMPOTENCY_CONFLICT,
                )
            return answered
        answered = self._executed(params)
        if self.hide:
            self.unseen.append(self.executions.pop())
        self.keys[params.idempotency_key] = (asked, answered)
        if self.lose:
            self.lose -= 1
            raise self.lost()
        return answered

    def recorded(self) -> list[ops.Execution]:
        return [*self.executions, *self.unseen]


def lost_on_first_fill(rig: Keyed) -> None:
    rig.fake.fill("1", "5", "230")
    rig.lose = 1
    with pytest.raises(CallFailed):
        run(rig.poll())


def test_a_lost_reply_then_an_order_change_books_the_fill_once() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    lost_on_first_fill(rig)
    rig.fake.held["1"] = replace(
        rig.fake.held["1"], status="canceled", updated_at=testing.NOW.replace(minute=31)
    )
    run(rig.poll())
    assert len(rig.recorded()) == 1 and in_book(rig) == Decimal(5)


def test_a_lost_reply_then_a_poll_with_nothing_changed_is_no_conflict() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    lost_on_first_fill(rig)
    run(rig.poll())
    assert len(rig.recorded()) == 1


def test_a_fill_sent_again_before_the_book_shows_it_is_the_same_request() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    rig.hide = True
    lost_on_first_fill(rig)
    run(rig.poll())
    assert len(rig.recorded()) == 1
    sent = rig.recorder.on("ReportExecution")
    assert len(sent) == 2 and sent[0] == sent[1]


def test_a_lost_reply_on_a_fill_on_no_placement_is_read_for_in_the_book() -> None:
    venue = FakeVenue("ACC-NUMBER-1")
    rig = Keyed(Recorder("broker"), broker=venue)
    venue.held["90"] = VenueOrder("90", "", "partially_filled", symbol="AAPL", side="buy",
                                  quantity=Decimal(5), filled=Decimal(2), average=Decimal(230),
                                  updated_at=testing.NOW)  # fmt: skip
    run(rig.poll())
    venue.fill("90", "4", "230")
    rig.lose = 1
    with pytest.raises(CallFailed):
        run(rig.poll())
    venue.held["90"] = replace(
        venue.held["90"], status="canceled", updated_at=testing.NOW.replace(minute=31)
    )
    run(rig.poll())
    assert len(rig.recorded()) == 1


def placed_rig(rig: Rig) -> None:
    held = rig.placement()
    rig.holds(held)
    run(rig.hear(held))


def test_a_streamed_fill_and_the_same_fill_polled_derive_one_id() -> None:
    def second(streamed: bool) -> str:
        recorder = Recorder("broker")
        rig = placed(recorder)
        rig.fake.fill("1", "4", "230")
        run(rig.poll())
        rig.fake.fill("1", "10", "231.2", last=False)
        if streamed:
            record = rig.fake.held["1"]
            fill = Fill(Decimal(6), Decimal(232), testing.NOW)
            run(rig.trader.on_update("fill", record, fill, "trading/stream-1.json"))
        else:
            run(rig.poll())
        return str(recorder.on("ReportExecution")[1].venue_execution_id)

    assert second(streamed=True) == second(streamed=False)


# ── The first source the book holds ───────────────────────────────────────


def test_an_adopted_placement_states_the_first_source_the_book_holds(caplog) -> None:
    recorder = Recorder("broker")
    rig = Rig(recorder)
    rig.watched.orders["1"] = Originated(
        venue_order_id="1",
        code=rig.code,
        instrument_id=testing.INSTRUMENT,
        currency="USD",
        side=ops.SIDE_BUY,
        filled=Decimal(2),
        average=Decimal(230),
        fills=[("F-1", Decimal(2), "2026-09-29")],
        executions={"F-1": "EXE-U1"},
    )
    working(rig, "2", held_fill("EXE-U1", "2", "F-1"))
    caplog.set_level(logging.WARNING, logger="meridian.roles.connectivity")
    run(rig.trader.start())
    rig.fake.fill("1", "5", "230")
    run(rig.poll())
    rig.fake.fill("1", "7", "230")
    run(rig.poll())
    sent = recorder.on("ReportExecution")
    assert [s.execution_id_source for s in sent] == [ops.EXECUTION_ID_SOURCE_VENUE] * 2
    notices = [
        r for r in caplog.records if PLC in r.getMessage() and "first fill" in r.getMessage()
    ]
    assert len(notices) == 1


def test_a_packages_fill_states_the_first_source_the_book_holds() -> None:
    async def fill(held: int | None, **more: object) -> list[int]:
        recorder = Recorder("broker-1")
        executions = []
        if held is not None:
            executions.append(
                ops.Execution(
                    execution_id="E-0",
                    placement_id="PLC-1",
                    venue_execution_id="EX:76:1",
                    execution_id_source=held,
                )  # fmt: skip
            )
        recorder.answer("ListOrders", lambda _: ops.ListOrdersResult(executions=executions))
        await packages.report_fill(
            recorder,
            placement_id="PLC-1",
            venue_account_code="A-1",
            venue_execution_id="EX:77:1",
            quantity=1,
            net_price=Money(Decimal("1.85"), "USD"),
            leg_fills=[],
            trade_time_ns=1,
            trade_date="2026-10-23",
            **more,
        )
        return [s.execution_id_source for s in recorder.on("ReportExecution")]

    derived_ = ops.EXECUTION_ID_SOURCE_DERIVED
    venue = ops.EXECUTION_ID_SOURCE_VENUE
    assert asyncio.run(fill(derived_)) == [derived_]
    assert asyncio.run(
        fill(ops.EXECUTION_ID_SOURCE_UNSPECIFIED, execution_id_source="derived")
    ) == [venue], "unstated in the book is the venue's"
    assert asyncio.run(fill(None, execution_id_source="derived")) == [derived_]


# ── The venue's nanoseconds kept ──────────────────────────────────────────


def test_a_time_stated_in_nanoseconds_keeps_them() -> None:
    at = connectivity.moment("2026-09-29T14:30:00.123456789Z")
    assert at is not None and _ns(at) == NOW_NS + 123_456_789
    assert _ns(connectivity.moment("2026-09-29T14:30:00.5Z")) == NOW_NS + 500_000_000
    assert as_decimal(testing.decimal("1")) == 1


# ── An adopted placement's base, across a restart ─────────────────────────


def adopted_after_history(tmp_path: Any, dk: bool = False) -> Rig:
    """Venue order 90 filled 10 at the first read (history), then to 15 on
    no placement (and, with `dk`, to 17 on no placement, that fill DK'd and
    left unplaced); a person's accept moves the fill to 15 onto the
    placement, and the venue fills it to 18, reported there."""
    rig = Rig(Recorder("broker"), broker=FakeVenue("ACC-NUMBER-1"))
    rig.watched = connectivity.Watched(tmp_path / "originated.json")
    rig.trader = rig.make()
    rig.fake.held["90"] = VenueOrder("90", "", "partially_filled", symbol="AAPL", side="buy",
                                     quantity=Decimal(30), filled=Decimal(10),
                                     average=Decimal(230), updated_at=testing.NOW)  # fmt: skip
    run(rig.poll())
    rig.fake.fill("90", "15", "230")
    run(rig.poll())
    if dk:
        rig.fake.fill("90", "17", "230")
        run(rig.poll())
    unplaced = rig.executions[0]
    unplaced.placement_id = PLC
    rig.holds(rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="90"))
    run(rig.hear(rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="90")))
    rig.fake.fill("90", "20" if dk else "18", "230")
    run(rig.poll())
    return rig


@pytest.mark.parametrize("dk", [False, True], ids=["history", "history-and-a-dk"])
def test_an_adopted_placement_after_a_restart_derives_no_fill_again(
    tmp_path: Any, dk: bool
) -> None:
    rig = adopted_after_history(tmp_path, dk)
    on_p = [s for s in rig.recorder.on("ReportExecution") if s.placement_id == PLC]
    assert [as_decimal(s.quantity) for s in on_p] == [Decimal(3)]
    rig.watched = connectivity.Watched(tmp_path / "originated.json")
    rig.trader = rig.make()
    run(rig.trader.start())
    run(rig.poll())
    on_p = [s for s in rig.recorder.on("ReportExecution") if s.placement_id == PLC]
    assert len(on_p) == 1, "the fill of 3 on the placement is not derived again"


# ── A fill the book refused is derived again from the book ────────────────


def test_a_fill_the_book_refused_is_not_sent_again_as_it_was() -> None:
    rig = placed(Recorder("broker"))
    executed = rig._executed
    refused: list[Any] = []

    def once(params: Any) -> ops.ReportExecutionResult:
        if not refused:
            refused.append(params)
            raise CommandRefused(
                "ReportExecution",
                "another source",
                sidecar_pb2.REFUSAL_REASON_EXECUTION_ID_SOURCE_CHANGED,
            )
        return executed(params)

    rig.recorder.answer("ReportExecution", once)
    rig.fake.fill("1", "5", "230")
    with contextlib.suppress(CommandRefused):
        run(rig.poll())
    # A person's execution on the placement, its ID stated as the venue's:
    # the book keeps one source a placement.
    rig.executions.append(
        held_fill(
            "EXE-HAND", "0", "H-1",
            kind=ops.EXECUTION_KIND_MANUAL,
            execution_id_source=ops.EXECUTION_ID_SOURCE_VENUE,
        )
    )  # fmt: skip
    run(rig.poll())
    sent = rig.recorder.on("ReportExecution")
    assert [s.execution_id_source for s in sent] == [
        ops.EXECUTION_ID_SOURCE_DERIVED,
        ops.EXECUTION_ID_SOURCE_VENUE,
    ], "derived again from the book, never the refused request"


# ── A kept request sent again before another is derived ───────────────────


def test_a_lost_reply_a_read_behind_then_an_order_change_books_the_fill_once() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    rig.hide = True
    lost_on_first_fill(rig)
    rig.fake.held["1"] = replace(
        rig.fake.held["1"], status="canceled", updated_at=testing.NOW.replace(minute=31)
    )
    run(rig.poll())
    assert len(rig.recorded()) == 1
    sent = rig.recorder.on("ReportExecution")
    assert len(sent) == 2 and sent[0] == sent[1], "the kept request, sent again as it was"


def test_a_fill_refused_outcome_not_known_a_read_behind_is_sent_again_as_it_was() -> None:
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    rig.hide = True
    rig.lost = lambda: CommandRefused(
        "ReportExecution", "not known", sidecar_pb2.REFUSAL_REASON_OUTCOME_NOT_KNOWN
    )
    rig.fake.fill("1", "5", "230")
    rig.lose = 1
    with contextlib.suppress(CommandRefused):
        run(rig.poll())
    rig.fake.held["1"] = replace(
        rig.fake.held["1"], status="canceled", updated_at=testing.NOW.replace(minute=31)
    )
    run(rig.poll())
    assert len(rig.recorded()) == 1
    sent = rig.recorder.on("ReportExecution")
    assert len(sent) == 2 and sent[0] == sent[1], "the kept request, sent again as it was"


def test_a_lost_reply_on_no_placement_a_read_behind_then_a_change_books_it_once() -> None:
    venue = FakeVenue("ACC-NUMBER-1")
    rig = Keyed(Recorder("broker"), broker=venue)
    venue.held["90"] = VenueOrder("90", "", "partially_filled", symbol="AAPL", side="buy",
                                  quantity=Decimal(5), filled=Decimal(2), average=Decimal(230),
                                  updated_at=testing.NOW)  # fmt: skip
    run(rig.poll())
    venue.fill("90", "4", "230")
    rig.hide = True
    rig.lose = 1
    with pytest.raises(CallFailed):
        run(rig.poll())
    venue.held["90"] = replace(
        venue.held["90"], status="canceled", updated_at=testing.NOW.replace(minute=31)
    )
    run(rig.poll())
    assert len(rig.recorded()) == 1
