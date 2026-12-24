"""An RFQ placement's quotes and their outcomes, told a book that keeps each
act under its key and moves an outcome only forward, as core does
(`order_decide.rs`, `report_placement_quote`), when a reply is lost or one is
refused."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from meridian.errors import CallFailed, CommandRefused
from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles.connectivity import VenueOrder, testing
from meridian.v1 import sidecar_pb2
from test_step_3d_once import _picked, _rfq_rig
from test_v27 import _minted

OPEN = ops.PLACEMENT_QUOTE_OUTCOME_OPEN
ACCEPTED = ops.PLACEMENT_QUOTE_OUTCOME_ACCEPTED
EXPIRED = ops.PLACEMENT_QUOTE_OUTCOME_EXPIRED
NOT_PICKED = ops.PLACEMENT_QUOTE_OUTCOME_NOT_PICKED
ENDS = (ACCEPTED, EXPIRED, NOT_PICKED, ops.PLACEMENT_QUOTE_OUTCOME_WITHDRAWN)


class Quotes:
    """The quotes the book holds, by the dealer's ID: what it answers each
    report of one, the first reply of each key in `lose` lost."""

    def __init__(self, rig: Any, *lose: str) -> None:
        self.keys: dict[str, tuple[bytes, Any]] = {}
        self.held: dict[str, int] = {}
        self.lose = list(lose)
        rig.recorder.answer("ReportPlacementQuote", self.report)

    def report(self, asked: Any) -> Any:
        key, said = asked.idempotency_key, asked.SerializeToString(deterministic=True)
        if key not in self.keys:
            named = asked.dealer_quote_id or asked.quote_id.removeprefix("PQT-")
            if self.held.get(named) in ENDS:
                raise CommandRefused(
                    "ReportPlacementQuote",
                    "its outcome moves only forward",
                    sidecar_pb2.REFUSAL_REASON_ORDER_STATE,
                )
            self.held[named] = asked.outcome
            self.keys[key] = (said, _minted(asked))
        before, answer = self.keys[key]
        if before != said:
            raise CommandRefused(
                "ReportPlacementQuote",
                "held with another request",
                sidecar_pb2.REFUSAL_REASON_IDEMPOTENCY_CONFLICT,
            )
        if key in self.lose:
            self.lose.remove(key)
            raise CallFailed("ReportPlacementQuote", "timeout", "the reply was lost")
        return answer


async def accepted(rig: Any) -> str:
    """An RFQ placement whose quote was picked and accepted, its venue order
    then filled 5 of 10."""
    held = rig.placement(placement_type=ops.PLACEMENT_TYPE_RFQ)
    rig.holds(held, order_type=ops.ORDER_TYPE_REQUEST_FOR_QUOTE)
    await rig.hear(held)
    await rig.hear(_picked(held))
    assert rig.venue.accepted == ["Q-B"]
    pid = str(held.placement_id)
    made = VenueOrder("V-RFQ-1", pid, "open", placed_at=testing.NOW, updated_at=testing.NOW,
                      quantity=Decimal(10))  # fmt: skip
    made = replace(made, filled=Decimal(5), average=Decimal("1.0850"))
    rig.venue.orders = lambda code: ([made], rig.venue.keep("orders", {}))
    return pid


def told(rig: Any) -> list[str]:
    """The events told of the placement, each once, in order."""
    every = {p.idempotency_key: p.event for p in rig.recorder.on("ReportPlacement")}
    return [ops.PlacementEvent.Name(e).removeprefix("PLACEMENT_EVENT_") for e in every.values()]


@pytest.mark.parametrize("lost", ["quote:PQT-Q-B:accepted", "quote:PQT-Q-A:not-picked"])
def test_a_lost_reply_to_a_quotes_outcome_holds_back_none_of_its_orders_fills(
    lost: str, tmp_path: Path
) -> None:
    async def go() -> None:
        rig = _rfq_rig(tmp_path / "sent.json")
        book = Quotes(rig, lost)
        await accepted(rig)
        await rig.poll(2)
        assert [as_decimal(e.quantity) for e in rig.executions] == [Decimal(5)]
        assert told(rig) == ["ACKNOWLEDGED"]
        assert book.held == {"Q-A": NOT_PICKED, "Q-B": ACCEPTED} and not book.lose
        assert not rig.trader.shown.error

    asyncio.run(go())


def test_an_accept_of_a_quote_the_book_holds_expired_is_named_and_its_order_followed(
    tmp_path: Path,
) -> None:
    async def go() -> None:
        rig = _rfq_rig(tmp_path / "sent.json")
        book = Quotes(rig)
        book.held["Q-B"] = EXPIRED
        rig.venue.quotes = lambda code, request_id: ([], "")
        pid = await accepted(rig)
        await rig.poll(2)
        assert [as_decimal(e.quantity) for e in rig.executions] == [Decimal(5)]
        assert told(rig) == ["ACKNOWLEDGED"] and book.held["Q-A"] == NOT_PICKED
        assert pid in rig.trader.shown.error and "ORDER_STATE" in rig.trader.shown.error

    asyncio.run(go())


def test_a_quote_whose_reply_was_lost_is_the_same_report_again_and_holds_up_no_other(
    tmp_path: Path,
) -> None:
    async def go() -> None:
        rig = _rfq_rig(tmp_path / "sent.json")
        held = rig.placement(placement_type=ops.PLACEMENT_TYPE_RFQ)
        book = Quotes(rig, f"quote:{held.placement_id}:Q-A", f"quote:PQT-Q-A:{EXPIRED}")
        rig.holds(held, order_type=ops.ORDER_TYPE_REQUEST_FOR_QUOTE)
        await rig.hear(held)
        assert book.held == {"Q-A": OPEN, "Q-B": OPEN}
        assert held.placement_id in rig.trader.shown.error
        await rig.poll()
        assert not rig.trader.shown.error
        # And so with a later outcome of one.
        rig.venue.expire = True
        await rig.poll()
        assert held.placement_id in rig.trader.shown.error
        await rig.poll()
        assert book.held == {"Q-A": EXPIRED, "Q-B": OPEN} and not book.lose
        assert not rig.trader.shown.error

    asyncio.run(go())
