"""Contract 32's refusals, over a real gRPC channel (the behaviour module
`refusals`; the record store interface, 4.6 and 5.3): a refusal beside
UNAVAILABLE that names a retry-after is waited out within the act's
deadline and asked again with the same key, one with none is raised at
once, a reason this SDK does not name is acted on by its status and
retry-after, and a report refused at its deadline is held by
`helpers.reports.Resend` and sent at the next pass. The behaviour cases
(tests/test_behaviours.py) hold the rule; these hold it on the wire."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator

import grpc
import pytest

import meridian
from conftest import FakeSidecar
from meridian.client import READ_DEADLINE, refusal_wait, unanswered
from meridian.helpers.reports import Resend
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.plugin.v1 import operations_pb2_grpc
from meridian.v1 import sidecar_pb2, sidecar_pb2_grpc

UNAVAILABLE = grpc.StatusCode.UNAVAILABLE


def refusal(reason: int, after: int = 0) -> sidecar_pb2.Refusal:
    return sidecar_pb2.Refusal(reason=reason, retry_after_seconds=after)


class Owned(operations_pb2_grpc.PluginOperationsServicer):
    """A sidecar whose owner refuses an act as it is told to, then records
    it; and refuses a report the same way."""

    def __init__(self) -> None:
        self.refusals: list[tuple[grpc.StatusCode, sidecar_pb2.Refusal]] = []
        self.keys: list[str] = []
        self.asked: list[float] = []
        self.reported: list[str] = []

    async def _refuse(self, context: grpc.aio.ServicerContext) -> None:
        if self.refusals:
            code, said = self.refusals.pop(0)
            await context.abort(
                code,
                "refused",
                trailing_metadata=(("meridian-refusal-bin", said.SerializeToString()),),
            )

    async def AcknowledgeAlert(self, request, context):  # noqa: N802
        self.asked.append(time.monotonic())
        self.keys.append(request.idempotency_key)
        await self._refuse(context)
        return ops.AcknowledgeAlertResult()

    async def ReportMissingInstrument(self, request, context):  # noqa: N802
        await self._refuse(context)
        self.reported.append(request.source)
        return ops.Published()


@pytest.fixture
async def owned() -> AsyncIterator[tuple[Owned, meridian.Plugin]]:
    service, held = FakeSidecar(), Owned()
    service.instance_id = "custody-1"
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


async def acknowledge(plugin: meridian.Plugin, key: str = "") -> ops.AcknowledgeAlertResult:
    params = ops.AcknowledgeAlertParams(idempotency_key=key)
    return await plugin._operate(plugin._operations().AcknowledgeAlert, params)


def test_unavailable_with_a_retry_after_is_waited_out_within_the_deadline() -> None:
    import random

    rng = random.Random(7)
    for reason in (
        sidecar_pb2.REFUSAL_REASON_NOT_THE_OWNER,
        sidecar_pb2.REFUSAL_REASON_WRITER_FENCED,
        sidecar_pb2.REFUSAL_REASON_DATABASE_UNAVAILABLE,
        max(sidecar_pb2.RefusalReason.values()) + 1,  # a reason added after this SDK
    ):
        waited = refusal_wait(refusal(reason, 1), UNAVAILABLE, 30, rng=rng)
        assert waited is not None and 1 <= waited <= 1.2, reason
    owner = refusal(sidecar_pb2.REFUSAL_REASON_NOT_THE_OWNER, 5)
    assert refusal_wait(owner, UNAVAILABLE, 2) is None  # past the deadline
    passed = refusal(sidecar_pb2.REFUSAL_REASON_DEADLINE_PASSED)
    assert refusal_wait(passed, UNAVAILABLE, 30) is None  # no retry-after
    # A read is never asked again on "not known"; an act is, with its key.
    not_known = refusal(sidecar_pb2.REFUSAL_REASON_OUTCOME_NOT_KNOWN)
    assert refusal_wait(not_known, grpc.StatusCode.UNKNOWN, 30, not_known_s=None) is None
    assert refusal_wait(not_known, grpc.StatusCode.UNKNOWN, 30) == 0.5


async def test_an_act_refused_not_the_owner_is_asked_again_under_its_key(owned) -> None:
    held, plugin = owned
    held.refusals = [(UNAVAILABLE, refusal(sidecar_pb2.REFUSAL_REASON_NOT_THE_OWNER, 1))]
    await acknowledge(plugin, "k-1")
    assert held.keys == ["k-1", "k-1"]
    assert held.asked[1] - held.asked[0] >= 1.0


async def test_an_unnamed_reason_is_asked_again_and_raised_by_its_number(owned) -> None:
    held, plugin = owned
    unnamed = max(sidecar_pb2.RefusalReason.values()) + 1
    held.refusals = [(UNAVAILABLE, refusal(unnamed, 1))]
    await acknowledge(plugin)
    assert len(held.keys) == 2 and held.keys[0] == held.keys[1]
    # Past its deadline it is raised, naming the number it carried.
    held.refusals = [(UNAVAILABLE, refusal(unnamed, 5))]
    token = READ_DEADLINE.set(2.0)
    try:
        with pytest.raises(meridian.CommandRefused) as caught:
            await acknowledge(plugin)
    finally:
        READ_DEADLINE.reset(token)
    assert caught.value.reason == unnamed and caught.value.reason_name == str(unnamed)
    assert caught.value.retryable


async def test_a_refusal_with_no_retry_after_is_raised_at_once(owned) -> None:
    held, plugin = owned
    held.refusals = [(UNAVAILABLE, refusal(sidecar_pb2.REFUSAL_REASON_DEADLINE_PASSED))]
    with pytest.raises(meridian.CommandRefused) as caught:
        await acknowledge(plugin)
    assert len(held.keys) == 1 and not caught.value.retryable


async def test_a_report_refused_at_its_deadline_is_held_and_sent_next_pass(owned) -> None:
    held, plugin = owned

    async def missing(code: str) -> object:
        return await plugin._operate(
            plugin._operations().ReportMissingInstrument,
            ops.ReportMissingInstrumentParams(source=code),
        )

    resend: Resend[str] = Resend(missing)
    held.refusals = [(UNAVAILABLE, refusal(sidecar_pb2.REFUSAL_REASON_NOT_THE_OWNER, 5))]
    token = READ_DEADLINE.set(2.0)  # a report given 2 s cannot wait 5
    try:
        assert not await resend.report("AAPL")
        assert await resend.report("MSFT")
    finally:
        READ_DEADLINE.reset(token)
    assert resend.refused_count == 1 and held.reported == ["MSFT"]
    assert await resend.next_pass() == ("AAPL",)
    assert held.reported == ["MSFT", "AAPL"]
    assert await resend.next_pass() == ()


async def test_a_final_refusal_of_a_report_is_raised(owned) -> None:
    held, plugin = owned

    async def missing(code: str) -> object:
        return await plugin._operate(
            plugin._operations().ReportMissingInstrument,
            ops.ReportMissingInstrumentParams(source=code),
        )

    resend: Resend[str] = Resend(missing)
    held.refusals = [(grpc.StatusCode.INVALID_ARGUMENT, refusal(0))]
    with pytest.raises(meridian.CallFailed):
        await resend.report("AAPL")
    assert resend.refused_count == 0


def test_an_unanswered_reason_is_named_or_kept_as_its_number() -> None:
    assert unanswered(ops.UNANSWERED_REASON_NOT_ASKED) == "UNANSWERED_REASON_NOT_ASKED"
    newer = max(ops.UnansweredReason.values()) + 1
    assert unanswered(newer) == newer
    read = ops.Unanswered(reason=newer)  # protobuf keeps an unknown number
    assert unanswered(read.reason) == newer


async def _refused_past_its_time(owned, refusals) -> Exception:
    """An act given two seconds, answered `refusals` in turn; what it raised."""
    held, plugin = owned
    held.refusals = list(refusals)
    given = READ_DEADLINE.set(2.0)
    try:
        with pytest.raises(meridian.MeridianError) as raised:
            await plugin._acts.acknowledge_alert(alert_id="ALT-1", idempotency_key="k-1")
    finally:
        READ_DEADLINE.reset(given)
    assert set(held.keys) == {"k-1"}
    return raised.value


@pytest.mark.parametrize(
    ("code", "reason", "after"),
    [
        (UNAVAILABLE, sidecar_pb2.REFUSAL_REASON_UNSPECIFIED, 5),
        (UNAVAILABLE, sidecar_pb2.REFUSAL_REASON_NOT_THE_OWNER, 5),
        (grpc.StatusCode.RESOURCE_EXHAUSTED, sidecar_pb2.REFUSAL_REASON_OVERLOADED, 5),
        # A command the component could not check, with no retry-after.
        (UNAVAILABLE, sidecar_pb2.REFUSAL_REASON_DATABASE_UNAVAILABLE, 0),
    ],
)
async def test_an_act_whose_reply_was_lost_is_not_known_though_refused_after(
    owned, code: grpc.StatusCode, reason: int, after: int
) -> None:
    """The refusal says its own attempt recorded nothing, and nothing of the
    one before it, so past its time the act is "not known" under its key,
    never raised as refused."""
    lost = refusal(sidecar_pb2.REFUSAL_REASON_OUTCOME_NOT_KNOWN)
    failed = await _refused_past_its_time(
        owned, [(grpc.StatusCode.UNKNOWN, lost), (code, refusal(reason, after))]
    )
    assert isinstance(failed, meridian.CallFailed) and failed.kind == "timeout"
    assert failed.idempotency_key == "k-1"  # type: ignore[attr-defined]
    assert len(owned[0].keys) == 2


async def test_an_act_only_refused_is_raised_as_refused(owned) -> None:
    """With no reply lost before it, a refusal whose wait does not fit is
    raised as it was said: nothing was recorded."""
    owner = refusal(sidecar_pb2.REFUSAL_REASON_NOT_THE_OWNER, 5)
    failed = await _refused_past_its_time(owned, [(UNAVAILABLE, owner)])
    assert isinstance(failed, meridian.CommandRefused)
    assert len(owned[0].keys) == 1


async def test_an_act_refused_with_no_reason_waits_its_retry_after(owned) -> None:
    """No reason and a retry-after is a refusal, not a reply lost: asked
    again no sooner than it says (bundle 32.1)."""
    held, plugin = owned
    held.refusals = [(UNAVAILABLE, refusal(sidecar_pb2.REFUSAL_REASON_UNSPECIFIED, 1))]
    await plugin._acts.acknowledge_alert(alert_id="ALT-1", idempotency_key="k-1")
    assert held.keys == ["k-1", "k-1"]
    assert held.asked[1] - held.asked[0] >= 1.0


async def test_a_reply_lost_then_the_keys_own_answer_is_raised_as_it_was_said(owned) -> None:
    """The book's refusal of the act under its key settles it."""
    conflict = refusal(sidecar_pb2.REFUSAL_REASON_IDEMPOTENCY_CONFLICT)
    lost = refusal(sidecar_pb2.REFUSAL_REASON_OUTCOME_NOT_KNOWN)
    failed = await _refused_past_its_time(
        owned, [(grpc.StatusCode.UNKNOWN, lost), (grpc.StatusCode.ABORTED, conflict)]
    )
    assert isinstance(failed, meridian.CommandRefused)
    assert failed.reason == sidecar_pb2.REFUSAL_REASON_IDEMPOTENCY_CONFLICT
