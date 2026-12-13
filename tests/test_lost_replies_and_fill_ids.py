"""An act's key, held across its re-sends.

- An act sent with no idempotency key is given one, 128 random bits, once:
  every re-send of that act carries it (a refusal for load waited out, and
  an outcome the far end could not know asked again), and the next act
  gets its own. A key the plugin gives is sent as given.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator

import grpc
import pytest

import meridian
from conftest import FakeSidecar
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.plugin.v1 import operations_pb2_grpc
from meridian.v1 import sidecar_pb2, sidecar_pb2_grpc

MINTED = re.compile(r"^[0-9a-f]{32}$")


def refusal(reason: int, after: int = 0) -> sidecar_pb2.Refusal:
    return sidecar_pb2.Refusal(reason=reason, retry_after_seconds=after)


class Book(operations_pb2_grpc.PluginOperationsServicer):
    """A sidecar answering acknowledgements: refusing each as it is told
    to (a status and a refusal), then answering; every request kept."""

    def __init__(self) -> None:
        self.refusals: list[tuple[grpc.StatusCode, sidecar_pb2.Refusal]] = []
        self.asked: list[ops.AcknowledgeFlagParams] = []

    async def AcknowledgeFlag(self, request, context):  # noqa: N802
        self.asked.append(request)
        if self.refusals:
            code, said = self.refusals.pop(0)
            await context.abort(
                code,
                "refused",
                trailing_metadata=(("meridian-refusal-bin", said.SerializeToString()),),
            )
        return ops.AcknowledgeFlagResult()


@pytest.fixture
async def book() -> AsyncIterator[tuple[Book, meridian.Plugin]]:
    service, held = FakeSidecar(), Book()
    service.instance_id = "oms-1"
    server = grpc.aio.server()
    sidecar_pb2_grpc.add_SidecarServiceServicer_to_server(service, server)
    operations_pb2_grpc.add_PluginOperationsServicer_to_server(held, server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    plugin = await meridian.connect(f"127.0.0.1:{port}", heartbeat=False, roles=[])
    try:
        yield held, plugin
    finally:
        await plugin.leave()
        await server.stop(grace=None)


async def test_an_act_sent_with_no_key_is_given_its_own(book) -> None:
    held, plugin = book
    await plugin._acts.acknowledge_flag(order_id="ORD-1", reason="late")
    await plugin._acts.acknowledge_flag(order_id="ORD-1", reason="late")
    first, second = (asked.idempotency_key for asked in held.asked)
    assert MINTED.match(first) and MINTED.match(second)
    assert first != second


async def test_a_key_the_plugin_gives_is_sent_as_given(book) -> None:
    held, plugin = book
    await plugin._acts.acknowledge_flag(order_id="ORD-1", idempotency_key="ack:ORD-1")
    assert [asked.idempotency_key for asked in held.asked] == ["ack:ORD-1"]


async def test_an_outcome_not_known_is_asked_again_under_the_same_key(book) -> None:
    held, plugin = book
    held.refusals = [
        (grpc.StatusCode.UNKNOWN, refusal(sidecar_pb2.REFUSAL_REASON_OUTCOME_NOT_KNOWN)),
        (grpc.StatusCode.UNKNOWN, refusal(sidecar_pb2.REFUSAL_REASON_OUTCOME_NOT_KNOWN)),
    ]
    await plugin._acts.acknowledge_flag(order_id="ORD-1", reason="late")
    keys = [asked.idempotency_key for asked in held.asked]
    assert len(keys) == 3 and len(set(keys)) == 1 and MINTED.match(keys[0])


async def test_a_refusal_for_load_is_asked_again_under_the_same_key(book) -> None:
    held, plugin = book
    held.refusals = [
        (grpc.StatusCode.RESOURCE_EXHAUSTED, refusal(sidecar_pb2.REFUSAL_REASON_OVERLOADED, 1))
    ]
    await plugin._acts.acknowledge_flag(order_id="ORD-1", reason="late")
    keys = [asked.idempotency_key for asked in held.asked]
    assert len(keys) == 2 and keys[0] == keys[1] and MINTED.match(keys[0])


async def test_another_refusal_is_raised_at_once(book) -> None:
    held, plugin = book
    held.refusals = [
        (grpc.StatusCode.ABORTED, refusal(sidecar_pb2.REFUSAL_REASON_IDEMPOTENCY_CONFLICT))
    ]
    with pytest.raises(meridian.CommandRefused):
        await plugin._acts.acknowledge_flag(order_id="ORD-1", reason="late")
    assert len(held.asked) == 1
