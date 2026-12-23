"""An act's key, held across its re-sends; a fill's derived ID and a bust's
key; the source of a fill's ID, kept per placement.

- An act sent with no idempotency key is given one, 128 random bits, once:
  every re-send of that act carries it (a refusal for load waited out, and
  an outcome the far end could not know asked again), and the next act
  gets its own. A key the plugin gives is sent as given.
- The connectivity Trader derives a fill's ID from the fill alone, as a
  venue stating only the order's cumulative quantity allows: the venue's
  order, the fill's place (one more than the executions held on it), the
  order's update time, the price as the venue stated it and the fill's own
  quantity. A bust is keyed as a fact, `fill:<level>:<ID>`. A fill booked
  under its earlier, cumulative ID is not reported again after the upgrade.
- Every venue fact states where its ID came from. A placement keeps its
  first fact's source: a later fact stating another is sent under the
  first, with a notice once, since the book would refuse it and the fill
  would be missing; a first fact that stated none is taken as the venue's.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
from collections.abc import AsyncIterator
from dataclasses import replace
from decimal import Decimal

import grpc
import pytest

import meridian
from conftest import FakeSidecar
from meridian._execution_id import derived, fact_key
from meridian.client import READ_DEADLINE, _translated
from meridian.helpers import packages
from meridian.operations import Money, as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.plugin.v1 import operations_pb2_grpc
from meridian.roles import connectivity
from meridian.roles.connectivity import VenueOrder, _trader, testing
from meridian.suites import Recorder
from meridian.v1 import sidecar_pb2, sidecar_pb2_grpc
from test_connectivity_trader import FakeVenue, Rig, placed, run

MINTED = re.compile(r"^[0-9a-f]{32}$")


def refusal(reason: int, after: int = 0) -> sidecar_pb2.Refusal:
    return sidecar_pb2.Refusal(reason=reason, retry_after_seconds=after)


class Book(operations_pb2_grpc.PluginOperationsServicer):
    """A sidecar answering acknowledgements: refusing each as it is told
    to (a status and a refusal), then answering; every request kept."""

    def __init__(self) -> None:
        self.refusals: list[tuple[grpc.StatusCode, sidecar_pb2.Refusal | None]] = []
        self.asked: list[ops.AcknowledgeFlagParams] = []

    async def AcknowledgeFlag(self, request, context):  # noqa: N802
        self.asked.append(request)
        if self.refusals:
            code, said = self.refusals.pop(0)
            if said is None:
                # Lost at the transport: no refusal beside the status.
                await context.abort(code, "lost")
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


@pytest.mark.parametrize(
    "code",
    [grpc.StatusCode.UNAVAILABLE, grpc.StatusCode.DEADLINE_EXCEEDED, grpc.StatusCode.UNKNOWN],
)
async def test_a_reply_lost_at_the_transport_is_asked_again_under_the_same_key(
    book, code: grpc.StatusCode
) -> None:
    held, plugin = book
    held.refusals = [(code, None)]
    await plugin._acts.acknowledge_flag(order_id="ORD-1", reason="late")
    keys = [asked.idempotency_key for asked in held.asked]
    assert len(keys) == 2 and keys[0] == keys[1] and MINTED.match(keys[0])


@pytest.mark.parametrize(
    ("code", "said"),
    [
        (grpc.StatusCode.UNAVAILABLE, None),
        (grpc.StatusCode.DEADLINE_EXCEEDED, None),
        (grpc.StatusCode.UNKNOWN, None),
        (grpc.StatusCode.UNKNOWN, refusal(sidecar_pb2.REFUSAL_REASON_OUTCOME_NOT_KNOWN)),
    ],
)
async def test_past_its_time_a_lost_reply_raises_with_the_key_it_was_sent_under(
    book, code: grpc.StatusCode, said: sidecar_pb2.Refusal | None
) -> None:
    held, plugin = book
    held.refusals = [(code, said)] * 20
    token = READ_DEADLINE.set(0.3)
    try:
        with pytest.raises(meridian.MeridianError) as raised:
            await plugin._acts.acknowledge_flag(order_id="ORD-1", reason="late")
    finally:
        READ_DEADLINE.reset(token)
    keys = {asked.idempotency_key for asked in held.asked}
    assert keys == {raised.value.idempotency_key}, "the caller can ask again under it"


def test_the_poll_goes_on_past_a_fill_whose_reply_was_lost_at_the_transport() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    rig.fake.fill("1", "4", "230")

    def lost(params: ops.ReportExecutionParams) -> ops.ReportExecutionResult:
        # What an act raises past its time when every reply was a bare
        # UNKNOWN: no refusal beside it, the fill perhaps recorded.
        failed = grpc.aio.AioRpcError(
            grpc.StatusCode.UNKNOWN, grpc.aio.Metadata(), grpc.aio.Metadata(), "lost"
        )
        _translated("ReportExecution", failed, params.idempotency_key)

    recorder.answer("ReportExecution", lost)
    rig.trader.poll_seconds = 0.01

    async def polled() -> bool:
        running = asyncio.create_task(rig.trader.run())
        await asyncio.sleep(0.2)
        alive = not running.done()
        running.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await running
        return alive

    assert asyncio.run(polled()), "a reply lost at the transport does not end the poll"
    sent = recorder.on("ReportExecution")
    assert len(sent) > 1 and all(each == sent[0] for each in sent), "kept, sent again as it was"


class FillsRefused(Book):
    """A sidecar refusing every fill for load, naming a retry-after."""

    async def ReportExecution(self, request, context):  # noqa: N802
        self.asked.append(request)
        said = refusal(sidecar_pb2.REFUSAL_REASON_OVERLOADED, 1)
        await context.abort(
            grpc.StatusCode.RESOURCE_EXHAUSTED,
            "refused",
            trailing_metadata=(("meridian-refusal-bin", said.SerializeToString()),),
        )


async def test_fills_refused_for_load_hold_a_poll_one_bounded_wait_together(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Three orders' fills refused for load, through a real client: sent
    first, each is given one bounded wait; kept, the Trader's lock is held
    one for them all, not as long as the client waits a refusal out."""
    monkeypatch.setattr(_trader, "_BOOK_SECONDS", 1.5, raising=False)
    monkeypatch.setattr(_trader, "_HURRIED_SECONDS", 0.2, raising=False)
    monkeypatch.setattr("meridian.client.LOAD_WAIT_MOST_SECONDS", 4.0)
    held = FillsRefused()
    server = grpc.aio.server()
    sidecar_pb2_grpc.add_SidecarServiceServicer_to_server(FakeSidecar(), server)
    operations_pb2_grpc.add_PluginOperationsServicer_to_server(held, server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    plugin = await meridian.connect(f"127.0.0.1:{port}", heartbeat=False, roles=[])
    try:
        rig = Rig(Recorder("broker"))
        orders = [rig.placement(f"PLC-01JAE0000000000000000000{n}") for n in (1, 2, 3)]
        rig.holds(*orders)
        await rig.hear(*orders)
        recorded = rig.recorder._operate

        async def operate(method: object, params: object) -> object:
            if isinstance(params, ops.ReportExecutionParams):
                return await plugin._operate(plugin._operations().ReportExecution, params)
            return await recorded(method, params)

        monkeypatch.setattr(rig.recorder, "_operate", operate)
        for n in ("1", "2", "3"):
            rig.fake.fill(n, "5", "230")
        loop = asyncio.get_running_loop()
        for most in (4.5, 2.5):
            before = loop.time()
            with contextlib.suppress(meridian.MeridianError):
                await rig.poll()
            assert loop.time() - before < most
        assert len({each.placement_id for each in held.asked}) == 3
    finally:
        await plugin.leave()
        await server.stop(grace=None)


async def test_another_refusal_is_raised_at_once(book) -> None:
    held, plugin = book
    held.refusals = [
        (grpc.StatusCode.ABORTED, refusal(sidecar_pb2.REFUSAL_REASON_IDEMPOTENCY_CONFLICT))
    ]
    with pytest.raises(meridian.CommandRefused):
        await plugin._acts.acknowledge_flag(order_id="ORD-1", reason="late")
    assert len(held.asked) == 1


# ── A fill's ID from the fill alone; a bust keyed as a fact ─────────────

NOW_NS = int(testing.NOW.timestamp()) * 1_000_000_000


def test_a_fill_on_a_placement_is_derived_from_the_fill_alone() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    rig.fake.fill("1", "4", "230")
    run(rig.poll(2))
    rig.fake.fill("1", "10", "231.2", last=False)
    run(rig.poll(2))
    first, second = recorder.on("ReportExecution")
    # The second's price stated is the order's average, never the one
    # computed from it (232).
    assert first.venue_execution_id == derived(
        "1", index=1, trade_time_ns=NOW_NS, price="230", quantity="4"
    )
    assert second.venue_execution_id == derived(
        "1", index=2, trade_time_ns=NOW_NS, price="231.2", quantity="6"
    )
    assert as_decimal(second.price.amount) == Decimal(232)
    assert [f.idempotency_key for f in (first, second)] == [
        fact_key(ops.FINALITY_LEVEL_FINAL, f.venue_execution_id) for f in (first, second)
    ]


def test_a_fill_on_no_placement_is_derived_from_the_fill_alone() -> None:
    recorder = Recorder("broker")
    venue = FakeVenue("ACC-NUMBER-1")
    rig = Rig(recorder, broker=venue)
    venue.held["90"] = VenueOrder("90", "", "partially_filled", symbol="AAPL", side="buy",
                                  quantity=Decimal(5), filled=Decimal(2), average=Decimal(230),
                                  updated_at=testing.NOW)  # fmt: skip
    run(rig.poll())
    venue.fill("90", "5", "230")
    run(rig.poll())
    (fill,) = recorder.on("ReportExecution")
    assert fill.venue_execution_id == derived(
        "90", index=1, trade_time_ns=NOW_NS, price="230", quantity="3"
    )
    assert fill.idempotency_key == fact_key(ops.FINALITY_LEVEL_FINAL, fill.venue_execution_id)


def test_a_bust_is_keyed_as_a_fact_and_the_next_fill_takes_the_next_place() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    rig.fake.fill("1", "4", "230")
    run(rig.poll())
    rig.fake.fill("1", "10", "230")
    run(rig.poll())
    rig.fake.held["1"] = replace(rig.fake.held["1"], filled=Decimal(4), last_fill=None)
    run(rig.poll())
    first, second, bust = recorder.on("ReportExecution")
    assert bust.supersedes == "EXE-2" and bust.venue_execution_id == connectivity.bust_id(
        second.venue_execution_id
    )
    assert bust.idempotency_key == fact_key(0, bust.venue_execution_id), "no level stated"
    rig.fake.fill("1", "10", "230")
    run(rig.poll())
    again = recorder.on("ReportExecution")[3]
    assert again.venue_execution_id == derived(
        "1", index=4, trade_time_ns=NOW_NS, price="230", quantity="6"
    ), "two fills and a bust held: the fourth place, never the busted fill's ID"


def test_a_fill_booked_under_its_cumulative_id_is_not_reported_after_the_upgrade() -> None:
    recorder = Recorder("broker")
    rig = Rig(recorder)
    rig.fake.held["1"] = VenueOrder("1", "PLC-01JAE00000000000000000001", "partially_filled",
                                    symbol="AAPL", side="buy", quantity=Decimal(10),
                                    filled=Decimal(4), average=Decimal(230),
                                    last_fill=(Decimal(4), Decimal(230)),
                                    updated_at=testing.NOW)  # fmt: skip
    rig.executions = [
        ops.Execution(
            execution_id="EXE-OLD",
            placement_id="PLC-01JAE00000000000000000001",
            venue_order_id="1",
            venue_execution_id="1:4",
            quantity=testing.decimal("4"),
        )
    ]
    rig.holds(rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1"))
    run(rig.trader.start())
    run(rig.poll(2))
    assert recorder.on("ReportExecution") == []
    rig.fake.fill("1", "10", "230")
    run(rig.poll())
    (fill,) = recorder.on("ReportExecution")
    assert as_decimal(fill.quantity) == Decimal(6) and fill.venue_execution_id == derived(
        "1", index=2, trade_time_ns=NOW_NS, price="230", quantity="6"
    )


def test_a_replaced_orders_fills_are_told_by_their_venue_order() -> None:
    def execution(eid: str, quantity: str, venue_order_id: str, venue_id: str) -> ops.Execution:
        return ops.Execution(
            execution_id=eid,
            placement_id="PLC-1",
            quantity=testing.decimal(quantity),
            venue_order_id=venue_order_id,
            venue_execution_id=venue_id,
        )

    executions = [
        execution("E1", "2", "ORD-1", "d1:" + "a" * 64),
        execution("E2", "3", "ORD-2", "d1:" + "b" * 64),
        execution("E3", "1", "ORD-1", "ORD-1:3"),
    ]
    assert connectivity.filled_in_book("PLC-1", executions) == Decimal(6)
    assert connectivity.filled_in_book("PLC-1", executions, besides="ORD-2") == Decimal(3)


# ── The source of a fill's ID, kept per placement ───────────────────────


def test_every_fill_and_bust_the_trader_derives_states_it_derived() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    rig.fake.fill("1", "10", "230")
    run(rig.poll())
    rig.fake.held["1"] = replace(rig.fake.held["1"], filled=Decimal(4), last_fill=None)
    run(rig.poll())
    fill, bust, refill = recorder.on("ReportExecution")
    assert bust.supersedes == "EXE-1" and as_decimal(refill.quantity) == Decimal(4)
    assert {s.execution_id_source for s in (fill, bust, refill)} == {
        ops.EXECUTION_ID_SOURCE_DERIVED
    }


def resumed(recorder: Recorder, first_source: int) -> Rig:
    """A placement working at the venue, 4 of 10 filled, whose first fill
    the book holds under `first_source`, worked again after a restart."""
    rig = Rig(recorder)
    rig.fake.held["1"] = VenueOrder(
        "1",
        "PLC-01JAE00000000000000000001",
        "partially_filled",
        symbol="AAPL",
        side="buy",
        quantity=Decimal(10),
        filled=Decimal(4),
        average=Decimal(230),
        updated_at=testing.NOW,
    )
    rig.executions = [
        ops.Execution(
            execution_id="EXE-FIRST",
            placement_id="PLC-01JAE00000000000000000001",
            venue_order_id="1",
            venue_execution_id="T-1",
            quantity=testing.decimal("4"),
            execution_id_source=first_source,
        )
    ]
    rig.holds(rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1"))
    run(rig.trader.start())
    return rig


@pytest.mark.parametrize(
    "first", [ops.EXECUTION_ID_SOURCE_VENUE, ops.EXECUTION_ID_SOURCE_UNSPECIFIED]
)
def test_a_placements_first_source_is_kept_with_a_notice_once(first: int, caplog) -> None:
    recorder = Recorder("broker")
    rig = resumed(recorder, first)
    caplog.set_level(logging.WARNING, logger="meridian.roles.connectivity")
    rig.fake.fill("1", "6", "230")
    run(rig.poll())
    rig.fake.fill("1", "10", "230")
    run(rig.poll())
    sent = recorder.on("ReportExecution")
    assert [s.execution_id_source for s in sent] == [ops.EXECUTION_ID_SOURCE_VENUE] * 2
    notices = [r for r in caplog.records if "PLC-01JAE00000000000000000001" in r.getMessage()]
    assert len(notices) == 1 and "venue" in notices[0].getMessage()


def test_a_placement_first_filled_derived_states_derived() -> None:
    recorder = Recorder("broker")
    rig = resumed(recorder, ops.EXECUTION_ID_SOURCE_DERIVED)
    rig.fake.fill("1", "10", "230")
    run(rig.poll())
    (sent,) = recorder.on("ReportExecution")
    assert sent.execution_id_source == ops.EXECUTION_ID_SOURCE_DERIVED


async def test_a_packages_fill_states_the_venues_source_unless_told() -> None:
    async def fill(**more: object) -> list[int]:
        recorder = Recorder("broker-1")
        await packages.report_fill(
            recorder,
            placement_id="PLC-1",
            venue_account_code="A-1",
            venue_execution_id="EX:77:1",
            quantity=1,
            net_price=Money(Decimal("1.85"), "USD"),
            leg_fills=[
                packages.LegFill("INS-C1", "buy", 1, Money(Decimal("4.20"), "USD"), "L1")
            ],
            trade_time_ns=1,
            trade_date="2026-10-23",
            **more,
        )
        return [s.execution_id_source for s in recorder.on("ReportExecution")]

    assert await fill() == [ops.EXECUTION_ID_SOURCE_VENUE] * 2
    assert await fill(execution_id_source="derived") == [ops.EXECUTION_ID_SOURCE_DERIVED] * 2
