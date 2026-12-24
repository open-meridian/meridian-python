"""A refusal that names a retry-after says nothing of the act: raised once
its wait does not fit the act's time, it is `retryable`, and the connectivity
`Trader` never counts it toward the refusals that drop a placement's event."""

from __future__ import annotations

from typing import Any

import grpc
import pytest

import meridian
from meridian.client import READ_DEADLINE
from meridian.roles.connectivity._telling import REFUSED_MOST
from meridian.suites import Recorder
from meridian.v1 import sidecar_pb2
from test_fills_read_from_the_book import PLC, Keyed, placed_rig, polled, refused
from test_lost_replies_and_fill_ids import book, refusal  # noqa: F401
from test_trader_rules import STOP, _raising, run, told

LOAD, AWAY = grpc.StatusCode.RESOURCE_EXHAUSTED, grpc.StatusCode.UNAVAILABLE
FOR_NOW = [
    pytest.param(LOAD, sidecar_pb2.REFUSAL_REASON_OVERLOADED, id="overloaded"),
    pytest.param(LOAD, sidecar_pb2.REFUSAL_REASON_RATE_LIMITED, id="rate limited"),
    pytest.param(AWAY, sidecar_pb2.REFUSAL_REASON_DATABASE_UNAVAILABLE, id="database away"),
    pytest.param(AWAY, 9999, id="a reason not named here"),
]


async def _refused(plugin: meridian.Plugin) -> meridian.CommandRefused:
    token = READ_DEADLINE.set(2.0)
    try:
        with pytest.raises(meridian.CommandRefused) as caught:
            await plugin._acts.acknowledge_flag(order_id="ORD-1", reason="late")
    finally:
        READ_DEADLINE.reset(token)
    return caught.value


@pytest.mark.parametrize(("code", "reason"), FOR_NOW)
async def test_an_act_refused_past_its_time_with_a_retry_after_is_retryable(
    book: Any,  # noqa: F811
    code: grpc.StatusCode,
    reason: Any,
) -> None:
    held, plugin = book
    held.refusals = [(code, refusal(reason, 5))]
    raised = await _refused(plugin)
    assert raised.reason == reason and raised.retryable
    assert len(held.asked) == 1, "five seconds do not fit in two"


async def test_a_refusal_with_no_retry_after_is_not_retryable(book: Any) -> None:  # noqa: F811
    held, plugin = book
    held.refusals = [(grpc.StatusCode.ABORTED, refusal(sidecar_pb2.REFUSAL_REASON_CLAIMED))]
    assert not (await _refused(plugin)).retryable


@pytest.mark.parametrize(("code", "reason"), FOR_NOW)
def test_a_refusal_with_a_retry_after_drops_no_event_however_often_it_comes(
    code: grpc.StatusCode, reason: Any
) -> None:
    """The stop's request, the end waiting behind it, refused for now more
    often than the count that drops one."""
    rig = Keyed(Recorder("broker"))
    placed_rig(rig)
    for row in ("RequestPlacementChange", "ReportPlacement"):
        rig.recorder.answer(row, _raising(refused(code, reason, 5)))
    run(rig.instruct(STOP))
    polled(rig, REFUSED_MOST + 5)
    assert PLC in rig.trader.shown.error
    said = told(rig)
    polled(rig, 1)
    assert said == ["request", "CANCELLED"] and not rig.trader.shown.error
