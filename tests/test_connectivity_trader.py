"""Connectivity's whole work (0.30.0; ruling 206): `meridian.roles.connectivity
.Trader` over a made-up venue held in memory, against the suites' `Recorder`
standing in for the sidecar -- a placement sent once with its ID as its
client order ID, fills as stated and as inferred into the book, a send never
answered resolved from the venue's orders, a restart sending nothing twice,
a cancel, a stop and a pause, a status not mapped, a rejection with nothing
sent, the catalogue on enabling trading, the trade date in the listing
market's zone, and the Trading page. FAKES ONLY: nothing here reaches a
broker. Alpaca's and Tradier's plugins run their own adapters and simulated
brokers through the same Trader in their tests."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import meridian
from meridian._execution_id import derived
from meridian.errors import MeridianError
from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import _tickers, connectivity
from meridian.roles.connectivity import (
    Asked,
    Catalogue,
    Change,
    ListedSymbol,
    Sent,
    VenueOrder,
    VenueQuote,
    VenueRefused,
    VenueUnanswered,
    testing,
)
from meridian.suites import Recorder
from meridian.testing import PageClient

#: A symbol whose send the made-up venue takes and never answers, and one it
#: refuses, and one whose order it holds in a status no mapping knows.
LOST, REFUSED, ODD = "LOST", "REFUSE", "ODD"


class FakeVenue:
    """A broker held in memory, read into the Trader's values. It changes an
    order in place and never its quantity, as Tradier's change of an order
    takes a type, duration, price and stop alone
    (https://docs.tradier.com/reference/brokerage-api-trading-change-order);
    that the order keeps its ID is not said there."""

    replace_quantity = "none"

    statuses = {
        "open": connectivity.WORKING,
        "partially_filled": connectivity.WORKING,
        "filled": connectivity.FILLED,
        "canceled": connectivity.CANCELLED,
        "rejected": connectivity.REJECTED,
    }
    sides = {ops.SIDE_BUY: "buy", ops.SIDE_SELL: "sell"}
    sides_said = {"buy": ops.SIDE_BUY, "sell": ops.SIDE_SELL}
    source = "fakeb"

    def __init__(self, code: str) -> None:
        self.code = code
        self.held: dict[str, VenueOrder] = {}
        self.kept: list[tuple[str, dict[str, Any]]] = []
        self.asked: list[tuple[str, str]] = []

    def accounts(self) -> tuple[str, ...]:
        return (self.code,)

    def catalogue(self, code: str) -> Catalogue:
        return (
            (ops.ORDER_TYPE_LIMIT, (ops.TIME_IN_FORCE_DAY,)),
            (ops.ORDER_TYPE_MARKET, (ops.TIME_IN_FORCE_DAY,)),
        )

    def keep(self, name: str, record: dict[str, Any]) -> str:
        self.kept.append((name, record))
        return f"trading/2026-09/{name}-{len(self.kept)}.json"

    def place(self, code: str, asked: Asked) -> tuple[VenueOrder, str]:
        self.asked.append(("place", asked.placement_id))
        if asked.symbol == REFUSED:
            raise VenueRefused(
                "40310000", "insufficient buying power", self.keep("refused", {})
            )
        order_id = str(len(self.held) + 1)
        status = "held" if asked.symbol == ODD else "open"
        order = VenueOrder(order_id, asked.placement_id, status, symbol=asked.symbol,
                           side="buy", quantity=asked.quantity, limit=asked.limit,
                           placed_at=testing.NOW, updated_at=testing.NOW)  # fmt: skip
        self.held[order_id] = order
        if asked.symbol == LOST:
            raise VenueUnanswered("timed out", self.keep("lost", {}))
        return order, self.keep("placed", {"client_order_id": asked.placement_id})

    def orders(self, code: str) -> tuple[list[VenueOrder], str]:
        return list(self.held.values()), self.keep("orders", {})

    def cancel(self, code: str, order_id: str) -> str:
        self.asked.append(("cancel", order_id))
        held = self.held[order_id]
        if held.status == "filled":
            raise VenueRefused("422", "Order is not open", self.keep("refused", {}))
        self.held[order_id] = replace(held, status="canceled")
        return self.keep("cancelled", {})

    def replace(
        self, code: str, order: VenueOrder | None, order_id: str, change: Change
    ) -> tuple[VenueOrder | None, str]:
        self.asked.append(("replace", order_id))
        held = replace(self.held[order_id], limit=change.limit)
        self.held[order_id] = held
        return held, self.keep("replaced", {})

    def not_replaceable(self, change: Change) -> str:
        return "it changes no order's quantity" if change.quantity_changed else ""

    def fill(self, order_id: str, filled: str, average: str, *, last: bool = True,
             at: datetime = testing.NOW) -> None:  # fmt: skip
        held = self.held[order_id]
        grown = Decimal(filled) - held.filled
        self.held[order_id] = replace(
            held,
            filled=Decimal(filled),
            average=Decimal(average),
            last_fill=(grown, Decimal(average)) if last else None,
            status="filled" if Decimal(filled) == held.quantity else "partially_filled",
            filled_at=at,
            updated_at=at,
        )


class Rig(testing.Rig):
    instance = "broker"
    code = "ACC-NUMBER-1"
    source = "fakeb"

    def connect(self, broker: Any) -> Any:
        self.fake = broker or FakeVenue(self.code)
        return self.fake


def run(work: Any) -> None:
    asyncio.run(work)


def placed(recorder: Recorder, *, quantity: str = "10", **rig: Any) -> Rig:
    made = Rig(recorder, **rig)
    held = made.placement(quantity=quantity)
    made.holds(held)
    run(made.hear(held))
    return made


def events(recorder: Recorder) -> list[str]:
    return [ops.PlacementEvent.Name(p.event) for p in recorder.on("ReportPlacement")]


def test_a_placement_is_sent_once_with_its_id_as_the_client_order_id() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    (order,) = rig.fake.held.values()
    assert order.client_order_id == "PLC-01JAE00000000000000000001" and order.symbol == "AAPL"
    (sent,) = recorder.on("ReportPlacement")
    assert sent.event == ops.PLACEMENT_EVENT_ACKNOWLEDGED and sent.venue_order_id == "1"
    assert sent.raw_record.key.startswith("trading/")
    assert rig.trader.working and rig.fake.asked == [("place", order.client_order_id)]


def test_fills_as_stated_and_as_inferred_go_into_the_book_once() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    rig.fake.fill("1", "4", "230")
    run(rig.poll(2))
    rig.fake.fill("1", "10", "231.2", last=False)
    run(rig.poll(2))
    fills = recorder.on("ReportExecution")
    assert [as_decimal(f.quantity) for f in fills] == [Decimal(4), Decimal(6)]
    # Each derived from the fill alone: its order, place, the order's time,
    # the price stated (the average, for the inferred) and its own quantity.
    ns = int(testing.NOW.timestamp()) * 1_000_000_000
    assert [f.venue_execution_id for f in fills] == [
        derived("1", index=1, trade_time_ns=ns, price="230", quantity="4"),
        derived("1", index=2, trade_time_ns=ns, price="231.2", quantity="6"),
    ]
    assert [f.idempotency_key for f in fills] == [
        f"fill:4:{f.venue_execution_id}" for f in fills
    ], "final, level 4"
    assert [f.kind for f in fills] == [ops.EXECUTION_KIND_VENUE_REPORTED,
                                       ops.EXECUTION_KIND_INFERRED]  # fmt: skip
    assert as_decimal(fills[1].price.amount) == Decimal(232)
    assert all(f.computed_settlement_date == "2026-09-30" for f in fills)
    assert all(f.trade_date == "2026-09-29" for f in fills)


def test_a_fills_trade_date_is_the_listing_markets_day() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    rig.fake.fill("1", "10", "230", at=datetime(2026, 9, 30, 2, 0, tzinfo=UTC))
    run(rig.poll())
    (fill,) = recorder.on("ReportExecution")
    assert fill.trade_date == "2026-09-29", "22:00 in New York is still the 29th"


def test_a_send_never_answered_is_resolved_from_the_orders_never_sent_again() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder, symbol=LOST)
    assert events(recorder) == ["PLACEMENT_EVENT_OUTCOME_UNKNOWN"]
    run(rig.poll())
    assert events(recorder)[-1] == "PLACEMENT_EVENT_ACKNOWLEDGED"
    assert [a for a in rig.fake.asked if a[0] == "place"] == [
        ("place", "PLC-01JAE00000000000000000001")
    ]


def test_a_refusal_is_the_placement_rejected_as_the_venue_said() -> None:
    recorder = Recorder("broker")
    placed(recorder, symbol=REFUSED)
    (rejected,) = recorder.on("ReportPlacement")
    assert rejected.rejection_reason == ops.REJECTION_REASON_VENUE_REJECTED
    assert (rejected.rejection_as_reported.scheme, rejected.rejection_as_reported.code) == (
        "fakeb:error", "40310000",
    )  # fmt: skip


def test_a_restart_never_sends_a_placement_twice(tmp_path: Path) -> None:
    recorder = Recorder("broker")
    rig = placed(recorder, sent=Sent(tmp_path / "trading" / "sent.json"))
    # Noted as a marker of its own before the send (0.37.0), never as a whole file.
    assert (tmp_path / "trading" / "sent" / "PLC-01JAE00000000000000000001").is_file()
    assert not (tmp_path / "trading" / "sent.json").exists()
    again = Recorder("broker")
    restarted = Rig(again, sent=Sent(tmp_path / "trading" / "sent.json"), broker=rig.fake)
    restarted.holds(restarted.placement())
    run(restarted.trader.start())
    run(restarted.poll())
    assert [a for a in rig.fake.asked if a[0] == "place"] == [
        ("place", "PLC-01JAE00000000000000000001")
    ]
    assert events(again) == ["PLACEMENT_EVENT_ACKNOWLEDGED"]


def test_a_cancel_the_ems_asks_for_is_sent_and_read_back() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    held = rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1")
    asked = testing.asking(held, ops.PLACEMENT_CHANGE_KIND_CANCEL)
    rig.holds(asked)
    run(rig.hear(asked))
    assert ("cancel", "1") in rig.fake.asked
    run(rig.poll())
    assert events(recorder)[-1] == "PLACEMENT_EVENT_CANCELLED"


def test_a_replace_is_sent_and_one_not_offered_rejected_with_nothing_sent() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    held = rig.placement(state=ops.PLACEMENT_STATE_WORKING, venue_order_id="1")
    asked = testing.asking(held, ops.PLACEMENT_CHANGE_KIND_REPLACE,
                           limit_price=testing.money("229.50"))  # fmt: skip
    rig.holds(asked)
    run(rig.hear(asked))
    replaced = recorder.on("ReportPlacement")[-1]
    assert replaced.event == ops.PLACEMENT_EVENT_REPLACED
    assert as_decimal(replaced.limit_price.amount) == Decimal("229.50")
    bigger = testing.asking(held, ops.PLACEMENT_CHANGE_KIND_REPLACE, "CRQ-2",
                            quantity=testing.decimal("15"))  # fmt: skip
    rig.holds(bigger)
    run(rig.hear(bigger))
    refused = recorder.on("ReportPlacement")[-1]
    assert refused.rejection_reason == ops.REJECTION_REASON_UNSUPPORTED
    assert [a for a in rig.fake.asked if a[0] == "replace"] == [("replace", "1")]


def test_a_stop_cancels_at_the_venue_naming_the_stop_and_a_pause_holds() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    run(rig.instruct(ops.TRADING_INSTRUCTION_VALUE_STOP))
    (change,) = recorder.on("RequestPlacementChange")
    assert change.cause.entry_id == "ENT-stop-1" and ("cancel", "1") in rig.fake.asked
    paused = Recorder("broker")
    held_back = Rig(paused)
    run(held_back.instruct(ops.TRADING_INSTRUCTION_VALUE_PAUSE))
    queued = held_back.placement()
    held_back.holds(queued)
    run(held_back.hear(queued))
    assert paused.on("ReportPlacement") == []
    run(held_back.instruct(ops.TRADING_INSTRUCTION_VALUE_ACTIVE))
    assert events(paused) == ["PLACEMENT_EVENT_ACKNOWLEDGED"]


def test_a_status_no_mapping_knows_is_an_unknown_outcome_as_reported() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder, symbol=ODD)
    run(rig.poll())
    unknown = recorder.on("ReportPlacement")[-1]
    assert unknown.unknown_reason == ops.UNKNOWN_REASON_VENUE_STATUS_NOT_MAPPED
    assert unknown.status_as_reported.code == "held"


def test_a_read_only_account_rejects_with_nothing_sent_and_enabling_publishes() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder, enabled=False)
    (rejected,) = recorder.on("ReportPlacement")
    assert rejected.rejection_reason == ops.REJECTION_REASON_UNSUPPORTED
    assert not [a for a in rig.fake.asked if a[0] == "place"]
    run(rig.trader.start())
    assert not recorder.on("ReportVenueCatalogue")[-1].catalogue.order_types
    run(rig.trader.enable(rig.code, {"enabled_by": "local|ada"}))
    offered = recorder.on("ReportVenueCatalogue")[-1].catalogue
    assert {t.order_type for t in offered.order_types} == {ops.ORDER_TYPE_LIMIT,
                                                           ops.ORDER_TYPE_MARKET}  # fmt: skip
    assert offered.execution_acknowledgement == ops.EXECUTION_ACKNOWLEDGEMENT_NONE


def test_the_trading_page_shows_counts_and_codes_only() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    run(rig.trader.poll())
    pages = meridian.Pages("Fake broker", kit="0.12.0")

    @pages.page("/admin/connections", "Trading", levels="admin",
                answers=connectivity.TradingRead, name="read_trading")  # fmt: skip
    def trading(request: meridian.Request) -> meridian.Response:
        read = connectivity.trading_read(
            rig.trader, [meridian.roles.data.Credential("API key", False)], "Paper"
        )
        return pages.answer("meridian/roles/connectivity/trading.html", read, venue="Fake",
                            may_enable=True, enable="/admin/connections/enable")  # fmt: skip

    client = PageClient(pages)
    shown = client.get("/admin/connections", "admin").text
    assert "No key yet" in shown and "ACC-NUMBER-1" in shown and "Enabled" in shown
    data = client.call_tool("read_trading", level="admin").data
    assert data["accounts"][0]["order_types"] == ["limit", "market"]
    assert data["working"] == 1 and data["environment"] == "Paper"
    assert connectivity.trading_read(None, [], "Live").accounts == []


def test_a_trader_is_told_its_market_zone() -> None:
    rig = Rig(Recorder("broker"))
    assert rig.trader.market_zone == ZoneInfo("America/New_York")
    assert rig.trader.price_places == connectivity.PRICE_PLACES == 8


def test_number_is_one_function_for_both_roles() -> None:
    """Ruling 212: `number` is defined once and both roles re-export it. What
    a broker sends -- its figures as text, JSON numbers read as Decimals or
    ints, missing or empty -- reads the same as connectivity's own did; what
    the contract's Decimal cannot carry (not finite, past 18 places or 38
    digits) is no number for either role."""
    from meridian.roles import data

    assert connectivity.number is data.number
    sent: list[tuple[object, Decimal | None]] = [
        ("10", Decimal(10)),
        ("230.50", Decimal("230.50")),
        (10, Decimal(10)),
        (Decimal("11.2"), Decimal("11.2")),
        ("-0.25", Decimal("-0.25")),
        (None, None),
        ("", None),
        ("n/a", None),
        (True, None),
        (0.1, None),
        ([1], None),
    ]
    for value, read in sent:
        assert connectivity.number(value) == read, value
    for beyond in ("NaN", "Infinity", "1." + "0" * 19, "1" * 39):
        assert connectivity.number(beyond) is None, beyond


# ── 0.31.0: charges and a stated settlement date (ruling 213, SnapTrade's) ──


class ChargingVenue(FakeVenue):
    """A venue stating charges in its activities, and fills' settlement dates."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.stated: list[connectivity.VenueCharge] = []
        self.settles = ""

    def charges(self, code: str) -> list[connectivity.VenueCharge]:
        return list(self.stated)

    def stated_settlement(self, code: str, order: VenueOrder, traded: Any) -> str:
        return self.settles


def test_a_fee_on_a_cancelled_placement_is_its_charge_once(tmp_path: Path) -> None:
    recorder = Recorder("broker")
    venue = ChargingVenue("ACC-NUMBER-1")
    rig = placed(recorder, broker=venue)
    rig.trader.charged = Sent(tmp_path / "charged.json")
    venue.held["1"] = replace(venue.held["1"], status="canceled")
    venue.stated = [
        connectivity.VenueCharge("act-1", "1", "fee", Decimal("-0.50"), "USD", "2026-09-29"),
        connectivity.VenueCharge("act-2", "9", "fee", Decimal("-1.00"), "USD"),
    ]
    run(rig.poll(3))
    (charge,) = recorder.on("ReportCharge")
    assert charge.placement_id == "PLC-01JAE00000000000000000001"
    assert charge.fee.kind == ops.FEE_KIND_CANCEL
    assert as_decimal(charge.fee.amount.amount) == Decimal("0.50")
    assert "act-1|PLC-01JAE00000000000000000001" in Sent(tmp_path / "charged.json")


def test_a_fee_on_a_placement_that_filled_is_not_its_charge() -> None:
    recorder = Recorder("broker")
    venue = ChargingVenue("ACC-NUMBER-1")
    rig = placed(recorder, broker=venue)
    venue.fill("1", "10", "230")
    venue.stated = [connectivity.VenueCharge("act-1", "1", "fee", Decimal("1"), "USD")]
    run(rig.poll(2))
    assert recorder.on("ReportCharge") == []


def test_a_commission_on_a_trade_is_reported_on_its_placement() -> None:
    recorder = Recorder("broker")
    venue = ChargingVenue("ACC-NUMBER-1")
    rig = placed(recorder, broker=venue)
    venue.fill("1", "10", "230")
    venue.stated = [
        connectivity.VenueCharge("act-3", "1", "commission", Decimal("1.25"), "USD")
    ]
    run(rig.poll(2))
    (charge,) = recorder.on("ReportCharge")
    assert charge.fee.kind == ops.FEE_KIND_COMMISSION


def test_a_fill_the_date_read_answers_none_takes_the_venues_stated_date() -> None:
    recorder = Recorder("broker")
    venue = ChargingVenue("ACC-NUMBER-1")
    rig = placed(recorder, broker=venue)
    recorder.answer("ComputeDate", lambda _: ops.ComputeDateResult())
    venue.fill("1", "10", "230")
    run(rig.poll())
    assert recorder.on("ReportExecution") == [], "no date at all: the fill waits"
    venue.settles = "2026-09-30"
    run(rig.poll())
    (fill,) = recorder.on("ReportExecution")
    assert (fill.settlement_date, fill.computed_settlement_date) == ("2026-09-30", "")


class AsyncVenue(FakeVenue):
    """An adapter whose client is async (0.31.0): the Trader awaits it."""

    async def orders(self, code: str) -> tuple[list[VenueOrder], str]:  # type: ignore[override]
        return super().orders(code)


def test_an_async_adapter_is_awaited() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder, broker=AsyncVenue("ACC-NUMBER-1"))
    rig.fake.fill("1", "10", "230")
    run(rig.poll())
    assert len(recorder.on("ReportExecution")) == 1


def test_an_orders_own_market_zone_sets_its_trade_date() -> None:
    recorder = Recorder("broker")
    rig = placed(recorder)
    rig.fake.fill("1", "10", "230", at=datetime(2026, 9, 29, 23, 0, tzinfo=UTC))
    rig.fake.held["1"] = replace(rig.fake.held["1"], market_zone=ZoneInfo("Asia/Tokyo"))
    run(rig.poll())
    (fill,) = recorder.on("ReportExecution")
    assert fill.trade_date == "2026-09-30", "08:00 on the 30th in Tokyo"


def test_what_an_order_had_filled_at_the_first_read_is_history() -> None:
    """A venue order no placement names, filled when the plugin first read
    the account, whatever its timestamps: its history, never reported; only
    what it fills after is."""
    recorder = Recorder("broker")
    venue = FakeVenue("ACC-NUMBER-1")
    rig = Rig(recorder, broker=venue)
    venue.held["90"] = VenueOrder("90", "", "partially_filled", symbol="AAPL", side="buy",
                                  quantity=Decimal(5), filled=Decimal(2), average=Decimal(230),
                                  updated_at=datetime(2030, 1, 1, tzinfo=UTC))  # fmt: skip
    run(rig.poll())
    assert recorder.on("ReportExecution") == [] and "90" in rig.trader.history
    venue.fill("90", "5", "230")
    run(rig.poll())
    (fill,) = recorder.on("ReportExecution")
    assert as_decimal(fill.quantity) == Decimal(3) and fill.placement_id == ""
    ns = int(testing.NOW.timestamp()) * 1_000_000_000
    assert fill.venue_execution_id == derived(
        "90", index=1, trade_time_ns=ns, price="230", quantity="3"
    )
    assert fill.idempotency_key == f"fill:4:{fill.venue_execution_id}"


# ── A record named by its ticker alone ──────────────────────────────────

#: The listing venue's master ID, as the platform names Apple's listing.
NASDAQ = "VEN-01M5XZVVMW5WSASNRRYCFJG0JN"
#: The rigs' clock, in nanoseconds.
NOW_NS = int(testing.NOW.timestamp()) * 10**9
SECOND = 10**9


def ticker_record(ticker: str, venue: str, **dated: int) -> ops.InstrumentRecord:
    """A record the platform minted: its listing by `ticker` under the
    listing venue, and no `symbol`."""
    return ops.InstrumentRecord(
        instrument_id=testing.INSTRUMENT,
        currency="USD",
        asset_class=ops.ASSET_CLASS_EQUITY,
        identifiers=[ops.Identifier(scheme="ticker", value=ticker, source=venue, **dated)],
    )


def echoed(ticker: str, venue: str) -> list[ListedSymbol]:
    """A broker listing the ticker asked, as it is, on the venue asked."""
    return [ListedSymbol(ticker, venue)]


class Core:
    """The deployment's record as core answers a `Trader`: read whole
    (`ResolveInstrument`), and a resolve joining its symbol where `joins`
    (an instance holding custody or data), or answered found with nothing
    joined (one holding connectivity alone: read only). Made after the rig,
    whose own answer it replaces."""

    def __init__(
        self, recorder: Recorder, record: ops.InstrumentRecord, *, joins: bool = True
    ) -> None:
        self.record, self.joins = record, joins
        self.resolved: list[ops.ResolveIdentifierParams] = []
        #: What a resolve answers instead, where a test says.
        self.answer: Any = None
        #: Done to the record as the resolve is answered: a person's write.
        self.meanwhile: Any = None
        recorder.answer("ResolveInstrument", self.read)
        recorder.answer("ResolveIdentifier", self.resolve)

    def read(self, _: Any) -> ops.ResolveInstrumentResult:
        held = ops.InstrumentRecord()
        held.CopyFrom(self.record)
        return ops.ResolveInstrumentResult(found=True, instrument=held)

    def resolve(self, params: ops.ResolveIdentifierParams) -> Any:
        self.resolved.append(params)
        if self.meanwhile is not None:
            self.meanwhile(self.record)
        if self.answer is not None:
            return self.answer(params)
        if self.joins:
            for asked in params.identifiers:
                if asked.scheme == "symbol":
                    self.record.identifiers.append(
                        ops.Identifier(
                            scheme="symbol", value=asked.value, source=asked.source,
                            valid_from_ns=params.as_of_ns,
                        )
                    )  # fmt: skip
        return ops.ResolveIdentifierResult(found=True, instrument_id=self.record.instrument_id)


class Routed(Rig):
    """A rig whose Trader lists the venues its connection routes to, and
    looks a ticker up at the broker by `listed_symbols`, which lists it."""

    ticker_venues: tuple[str, ...] = (NASDAQ,)
    symbol_of_ticker: Any = None
    listed_symbols: Any = staticmethod(echoed)
    ticker_asset_classes: Any = None
    now: Any = staticmethod(testing.clock)

    def make(self) -> connectivity.Trader:
        trader = connectivity.Trader(
            lambda: self.venue,
            now=self.now,
            sent=self.sent,
            enabled=self.enabled,
            scope=lambda: self.scope,
            watched=self.watched,
            market_zone=self.market_zone,
            latency=self.latency,
            ticker_venues=self.ticker_venues,
            symbol_of_ticker=self.symbol_of_ticker,
            listed_symbols=self.listed_symbols,
            ticker_asset_classes=self.ticker_asset_classes,
        )
        self.recorder.bind(trader)
        trader.started.set()
        return trader


def market_day(
    recorder: Recorder, record: ops.InstrumentRecord, kind: type[Rig] = Routed, **rig: Any
) -> Rig:
    """A queued market day placement for `record`'s instrument, heard, the
    deployment's record answered by a `Core` that joins."""
    made = kind(recorder, **rig)
    Core(recorder, record)
    held = made.placement(tif=ops.TIME_IN_FORCE_DAY)
    made.holds(held, order_type=ops.ORDER_TYPE_MARKET)
    run(made.hear(held))
    return made


#: The reason an unsupported rejection keeps where no ticker is listed.
NO_TICKER = (
    "the instrument's record holds no symbol under fakeb, "
    "and no ticker under a venue this connection routes to"
)
#: Where it holds none and nothing is looked up.
NO_LOOKUP = "the instrument's record holds no symbol under fakeb to place it under"


def why_rejected(rig: Rig) -> str:
    """The reason kept beside an unsupported rejection."""
    ((_, kept),) = [held for held in rig.fake.kept if held[0] == "offered"]
    return str(kept["stated"]["why"])


def test_a_record_named_by_its_ticker_under_a_listed_venue_is_placed_by_the_lookup() -> None:
    recorder = Recorder("broker")
    rig = market_day(recorder, ticker_record("AAPL", NASDAQ))
    (order,) = rig.fake.held.values()
    assert order.symbol == "AAPL"
    assert rig.fake.asked == [("place", "PLC-01JAE00000000000000000001")]
    (sent,) = recorder.on("ReportPlacement")
    assert sent.event == ops.PLACEMENT_EVENT_ACKNOWLEDGED
    assert len(recorder.on("ResolveIdentifier")) == 1, "recorded, then sent"
    assert recorder.on("ResolveVenue") == [], "a listed VEN- ID is matched as it is"


def test_a_ticker_under_a_venue_not_listed_is_rejected_with_nothing_placed() -> None:
    recorder = Recorder("broker")
    recorder.answer(
        "ResolveVenue",
        lambda _: ops.ResolveVenueResult(
            found=True, venue=ops.VenueRecord(venue_id="VEN-XLON")
        ),
    )
    rig = market_day(recorder, ticker_record("AAPL", "VEN-01OTHERVENUE0000000000000"))
    (rejected,) = recorder.on("ReportPlacement")
    assert rejected.event == ops.PLACEMENT_EVENT_REJECTED
    assert rejected.rejection_reason == ops.REJECTION_REASON_UNSUPPORTED
    assert not rig.fake.held and not [a for a in rig.fake.asked if a[0] == "place"]
    assert why_rejected(rig) == NO_TICKER


def test_a_plugin_listing_no_venue_looks_nothing_up() -> None:
    recorder = Recorder("broker")
    called: list[str] = []

    class Unlisted(Routed):
        ticker_venues = ()
        listed_symbols = staticmethod(lambda ticker, venue: called.append(ticker) or [])

    rig = market_day(recorder, ticker_record("AAPL", NASDAQ), Unlisted)
    (rejected,) = recorder.on("ReportPlacement")
    assert rejected.rejection_reason == ops.REJECTION_REASON_UNSUPPORTED
    assert not [a for a in rig.fake.asked if a[0] == "place"]
    assert why_rejected(rig) == NO_LOOKUP
    assert called == [] and recorder.on("ResolveVenue") == []
    # A record holding a symbol under the venue's source is placed by it.
    again = Recorder("broker")
    held = market_day(again, testing.instrument("AAPL", "fakeb"), Unlisted)
    assert [o.symbol for o in held.fake.held.values()] == ["AAPL"]


def test_a_symbol_under_the_source_comes_before_a_ticker() -> None:
    recorder = Recorder("broker")
    record = ticker_record("AAPL", NASDAQ)
    record.identifiers.append(ops.Identifier(scheme="symbol", value="AAPL.O", source="fakeb"))
    rig = market_day(recorder, record)
    assert [o.symbol for o in rig.fake.held.values()] == ["AAPL.O"]
    assert recorder.on("ResolveIdentifier") == []


def test_a_ticker_under_a_mic_is_placed_where_the_mic_names_a_listed_venue() -> None:
    recorder = Recorder("broker")
    asked: list[str] = []

    def by_mic(params: Any) -> ops.ResolveVenueResult:
        (named,) = params.identifiers
        asked.append(f"{named.scheme}:{named.value}")
        known = {"XNAS": NASDAQ}.get(named.value, "")
        return ops.ResolveVenueResult(found=bool(known), venue=ops.VenueRecord(venue_id=known))

    recorder.answer("ResolveVenue", by_mic)
    rig = market_day(recorder, ticker_record("AAPL", "XNAS"))
    assert [o.symbol for o in rig.fake.held.values()] == ["AAPL"]
    assert asked == ["iso10383:XNAS"]
    # A MIC naming another venue, or none, is not one it routes to.
    other = Recorder("broker")
    other.answer("ResolveVenue", by_mic)
    refused = market_day(other, ticker_record("AAPL", "XLON"))
    assert not refused.fake.held


def test_a_ticker_no_longer_valid_is_not_placed() -> None:
    recorder = Recorder("broker")
    ended = int(testing.NOW.timestamp() * 1e9) - 1
    rig = market_day(recorder, ticker_record("AAPL", NASDAQ, valid_until_ns=ended))
    assert not rig.fake.held
    assert why_rejected(rig) == NO_TICKER


def test_a_ticker_valid_only_from_later_is_not_placed() -> None:
    recorder = Recorder("broker")
    rig = market_day(recorder, ticker_record("AAPL", NASDAQ, valid_from_ns=NOW_NS + 1))
    assert not rig.fake.held and why_rejected(rig) == NO_TICKER


def test_a_ticker_valid_until_now_is_not_placed() -> None:
    recorder = Recorder("broker")
    rig = market_day(recorder, ticker_record("AAPL", NASDAQ, valid_until_ns=NOW_NS))
    assert not rig.fake.held and why_rejected(rig) == NO_TICKER


def test_a_mic_the_plugin_lists_matches_its_venue_and_the_lookup_is_given_it() -> None:
    recorder = Recorder("broker")
    seen: list[tuple[str, str]] = []
    recorder.answer(
        "ResolveVenue",
        lambda p: ops.ResolveVenueResult(found=True, venue=ops.VenueRecord(venue_id=NASDAQ)),
    )

    class ByMic(Routed):
        ticker_venues = ("XNAS",)
        listed_symbols = staticmethod(
            lambda ticker, venue: seen.append((ticker, venue)) or echoed(ticker, venue)
        )

    rig = market_day(recorder, ticker_record("AAPL", NASDAQ), ByMic)
    assert [o.symbol for o in rig.fake.held.values()] == ["AAPL"]
    assert seen == [("AAPL", "XNAS")], "the venue as the plugin listed it, its MIC"


def test_a_ticker_under_a_mic_naming_another_venue_is_rejected() -> None:
    recorder = Recorder("broker")
    asked: list[str] = []

    def by_mic(params: Any) -> ops.ResolveVenueResult:
        (named,) = params.identifiers
        asked.append(named.value)
        return ops.ResolveVenueResult(found=True, venue=ops.VenueRecord(venue_id="VEN-XLON"))

    recorder.answer("ResolveVenue", by_mic)
    rig = market_day(recorder, ticker_record("AAPL", "XLON"))
    assert asked == ["XLON"], "the record's MIC is asked, and names another venue"
    assert not rig.fake.held and why_rejected(rig) == NO_TICKER


# ── The venue master failing, two tickers, a restart: never the wrong security ──


def test_a_venue_master_failing_rejects_naming_it_with_nothing_placed() -> None:
    recorder = Recorder("broker")

    def down(_: Any) -> Any:
        raise MeridianError("the sidecar is unavailable")

    recorder.answer("ResolveVenue", down)
    rig = market_day(recorder, ticker_record("AAPL", "XNAS"))
    (rejected,) = recorder.on("ReportPlacement")
    assert rejected.rejection_reason == ops.REJECTION_REASON_UNSUPPORTED
    assert not rig.fake.held and "venue master" in why_rejected(rig)


def test_two_tickers_under_one_listed_venue_reject_naming_both() -> None:
    recorder = Recorder("broker")
    record = ticker_record("FB", NASDAQ, valid_from_ns=1_330_000_000 * 10**9)
    record.identifiers.append(
        ops.Identifier(
            scheme="ticker", value="META", source=NASDAQ, valid_from_ns=1_655_000_000 * 10**9
        )
    )
    rig = market_day(recorder, record)
    assert not rig.fake.held
    assert "more than one ticker" in why_rejected(rig)


def ticker_placement(rig: Rig, pid: str, order_id: str) -> ops.Placement:
    return rig.placement(pid, state=ops.PLACEMENT_STATE_WORKING, venue_order_id=order_id)


def test_a_start_with_a_failing_lookup_works_every_placement_again() -> None:
    recorder = Recorder("broker")
    called: list[str] = []

    def failing(ticker: str, venue: str) -> list[ListedSymbol]:
        called.append(ticker)
        raise KeyError(ticker)

    class Raising(Routed):
        listed_symbols = staticmethod(failing)

    broker = FakeVenue(Rig.code)
    for order_id in ("1", "2"):
        broker.held[order_id] = VenueOrder(
            order_id, f"PLC-01JAE0000000000000000000{order_id}", "open", symbol="AAPL",
            side="buy", quantity=Decimal(10), placed_at=testing.NOW, updated_at=testing.NOW,
        )  # fmt: skip
    rig = Raising(recorder, broker=broker)
    Core(recorder, ticker_record("AAPL", NASDAQ))
    first = ticker_placement(rig, "PLC-01JAE00000000000000000001", "1")
    second = ticker_placement(rig, "PLC-01JAE00000000000000000002", "2")
    rig.holds(first, second, order_type=ops.ORDER_TYPE_MARKET)
    run(rig.trader.start())
    assert set(rig.trader.working) == {first.placement_id, second.placement_id}
    broker.fill("2", "10", "230")
    run(rig.poll())
    assert [f.placement_id for f in recorder.on("ReportExecution")] == [second.placement_id]
    assert called == [], "a placement worked again is never looked up again"


def test_a_restart_works_a_ticker_placement_under_the_symbol_it_sent(tmp_path: Path) -> None:
    recorder = Recorder("broker")
    sent = tmp_path / "trading" / "sent.json"
    rig = market_day(recorder, ticker_record("AAPL", NASDAQ), sent=Sent(sent))
    assert [o.symbol for o in rig.fake.held.values()] == ["AAPL"]
    # Restarted with the lookup and the list gone, and the record holding no
    # symbol: the symbol sent is read back.
    again = Recorder("broker")

    class Unlisted(Routed):
        ticker_venues = ()
        listed_symbols = None

    restarted = Unlisted(again, sent=Sent(sent), broker=rig.fake)
    Core(again, ticker_record("AAPL", NASDAQ))
    restarted.holds(
        ticker_placement(restarted, "PLC-01JAE00000000000000000001", "1"),
        order_type=ops.ORDER_TYPE_MARKET,
    )
    run(restarted.trader.start())
    (worked,) = restarted.trader.working.values()
    assert worked.symbol == "AAPL"
    rig.fake.fill("1", "10", "230")
    run(restarted.poll())
    assert len(again.on("ReportExecution")) == 1
    assert again.on("ReportMissingInstrument") == [] and again.on("ResolveVenue") == []


class Quoting(FakeVenue):
    """The made-up broker taking RFQ placements: one dealer's quote, and an
    order made of the quote accepted."""

    def catalogue(self, code: str) -> Catalogue:
        return ((ops.ORDER_TYPE_REQUEST_FOR_QUOTE, (ops.TIME_IN_FORCE_DAY,)),)

    def placement_types(self, code: str) -> tuple[int, ...]:
        return (ops.PLACEMENT_TYPE_RFQ,)

    def request_quotes(self, code: str, asked: Asked) -> tuple[str, str]:
        self.asked.append(("rfq", asked.symbol))
        return "QR-1", self.keep("quote-request", {})

    def quotes(self, code: str, request_id: str) -> tuple[list[VenueQuote], str]:
        quote = VenueQuote(
            "DLR-A", "Q-A", "sell", Decimal("230"), Decimal(10), received_at=testing.NOW
        )
        return [quote], self.keep("quotes", {})

    def accept_quote(
        self, code: str, request_id: str, quote: VenueQuote, asked: Asked
    ) -> tuple[VenueOrder, str]:
        self.asked.append(("accept", asked.symbol))
        order = VenueOrder("R-1", asked.placement_id, "open", symbol=asked.symbol,
                           placed_at=testing.NOW, updated_at=testing.NOW)  # fmt: skip
        return order, self.keep("accepted", {})


def picked(rig: Rig) -> ops.Placement:
    """The RFQ placement as the book holds it once its ems picked the quote."""
    held = rig.placement(state=ops.PLACEMENT_STATE_SENT, placement_type=ops.PLACEMENT_TYPE_RFQ)
    held.picked_quote_id = "PQT-Q-A"
    held.quotes.append(
        ops.PlacementQuote(
            quote_id="PQT-Q-A", dealer_id="VEN-DLR-A", dealer_quote_id="Q-A",
            side=ops.SIDE_SELL, outcome=ops.PLACEMENT_QUOTE_OUTCOME_PICKED,
            price=testing.money("230"),
        )
    )  # fmt: skip
    return held


def quoting(recorder: Recorder, record: ops.InstrumentRecord) -> None:
    Core(recorder, record)
    recorder.answer(
        "ResolveVenue",
        lambda p: ops.ResolveVenueResult(found=True, venue=ops.VenueRecord(venue_id="VEN-DLR")),
    )
    recorder.answer(
        "ReportPlacementQuote",
        lambda p: ops.ReportPlacementQuoteResult(
            placement=ops.Placement(
                quotes=[ops.PlacementQuote(quote_id="PQT-Q-A", dealer_quote_id="Q-A")]
            )
        ),
    )


def test_an_rfq_accepted_after_a_restart_asks_under_the_symbol_sent(tmp_path: Path) -> None:
    sent = tmp_path / "trading" / "sent.json"
    recorder = Recorder("broker")
    rig = Routed(recorder, sent=Sent(sent), broker=Quoting(Rig.code))
    quoting(recorder, ticker_record("AAPL", NASDAQ, valid_until_ns=NOW_NS + SECOND))
    held = rig.placement(placement_type=ops.PLACEMENT_TYPE_RFQ)
    rig.holds(held, order_type=ops.ORDER_TYPE_REQUEST_FOR_QUOTE)
    run(rig.hear(held))
    assert rig.fake.asked == [("rfq", "AAPL")]
    # Restarted two seconds on, the ticker no longer valid and the record
    # holding no symbol: accepted under the symbol it was sent under.
    again = Recorder("broker")

    class Later(Routed):
        now = staticmethod(lambda: testing.NOW + timedelta(seconds=2))

    restarted = Later(again, sent=Sent(sent), broker=rig.fake)
    quoting(again, ticker_record("AAPL", NASDAQ, valid_until_ns=NOW_NS + SECOND))
    restarted.holds(picked(restarted), order_type=ops.ORDER_TYPE_REQUEST_FOR_QUOTE)
    run(restarted.trader.start())
    run(restarted.trader.poll())
    assert rig.fake.asked == [("rfq", "AAPL"), ("accept", "AAPL")]


def test_an_rfq_accept_with_no_symbol_is_never_sent(tmp_path: Path) -> None:
    record = ticker_record("AAPL", NASDAQ, valid_until_ns=NOW_NS)
    sent = Sent(tmp_path / "trading" / "sent.json")
    sent.note("PLC-01JAE00000000000000000001")
    recorder = Recorder("broker")
    rig = Routed(recorder, sent=sent, broker=Quoting(Rig.code))
    quoting(recorder, record)
    rig.holds(picked(rig), order_type=ops.ORDER_TYPE_REQUEST_FOR_QUOTE)
    run(rig.trader.start())
    run(rig.trader.poll())
    assert rig.fake.asked == [], "no symbol known: the accept is refused"
    assert "accept:PLC-01JAE00000000000000000001:PQT-Q-A" not in sent


def test_a_mics_venue_is_asked_again_after_its_age_limit() -> None:
    answers = iter(("VEN-A", "VEN-B"))
    asked: list[int] = []

    class Master:
        async def resolve_venue(self, identifiers: Any, as_of_ns: int) -> Any:
            asked.append(as_of_ns)
            venue = ops.VenueRecord(venue_id=next(answers))
            return ops.ResolveVenueResult(found=True, venue=venue)

    venues, master, at = _tickers.TickerVenues(("XNAS",)), Master(), 10**18
    assert run_answer(venues.venue_id(master, "XNAS", at)) == "VEN-A"
    assert run_answer(venues.venue_id(master, "XNAS", at + 1)) == "VEN-A"
    later = at + _tickers.VENUE_AGE_NS
    assert run_answer(venues.venue_id(master, "XNAS", later)) == "VEN-B"
    assert asked == [at, later]


def run_answer(work: Any) -> Any:
    return asyncio.run(work)


class ClassLevel(connectivity.Trader):
    """A plugin's Trader naming its venues and its lookup in its class."""

    ticker_venues = (NASDAQ,)

    def listed_symbols(self, ticker: str, venue: str) -> list[ListedSymbol]:
        return echoed(ticker, venue)


class Subclassed(Rig):
    given: dict[str, Any] = {}

    def make(self) -> connectivity.Trader:
        trader = ClassLevel(
            lambda: self.venue,
            now=testing.clock,
            sent=self.sent,
            enabled=self.enabled,
            scope=lambda: self.scope,
            watched=self.watched,
            market_zone=self.market_zone,
            latency=self.latency,
            **self.given,
        )
        self.recorder.bind(trader)
        trader.started.set()
        return trader


def test_a_subclass_naming_its_venues_and_lookup_in_its_class_is_honoured() -> None:
    rig = market_day(Recorder("broker"), ticker_record("BRK.B", NASDAQ), Subclassed)
    assert [o.symbol for o in rig.fake.held.values()] == ["BRK.B"]


def test_an_argument_given_overrides_the_class() -> None:
    class Unlisting(Subclassed):
        given = {"listed_symbols": lambda ticker, venue: []}

    none = market_day(Recorder("broker"), ticker_record("BRK.B", NASDAQ), Unlisting)
    assert not none.fake.held
    assert why_rejected(none) == (
        "the instrument's record holds no symbol under fakeb, "
        "and fakeb lists no symbol equal to its ticker BRK.B"
    )

    class Unlisted(Subclassed):
        given = {"ticker_venues": ()}

    refused = market_day(Recorder("broker"), ticker_record("BRK.B", NASDAQ), Unlisted)
    assert not refused.fake.held
    assert why_rejected(refused) == NO_LOOKUP


# ── The asset classes a plugin reads tickers for: equity unless it says ──

#: The reason kept where a record's asset class is not one the plugin reads.
NOT_ITS_CLASS = (
    "the instrument's record holds no symbol under fakeb, "
    "and the plugin reads no ticker for its asset class"
)


def classed(asset_class: Any, **more: Any) -> ops.InstrumentRecord:
    record = ticker_record("AAPL", NASDAQ)
    record.asset_class = asset_class
    for name, value in more.items():
        setattr(record, name, value)
    return record


def test_an_option_record_holding_only_a_ticker_is_rejected_with_nothing_placed() -> None:
    recorder = Recorder("broker")
    option = classed(
        ops.ASSET_CLASS_DERIVATIVE, instrument_type=ops.INSTRUMENT_TYPE_LISTED_OPTION
    )
    rig = market_day(recorder, option)
    (rejected,) = recorder.on("ReportPlacement")
    assert rejected.rejection_reason == ops.REJECTION_REASON_UNSUPPORTED
    assert not rig.fake.held and not [a for a in rig.fake.asked if a[0] == "place"]
    assert why_rejected(rig) == NOT_ITS_CLASS


def test_a_ticker_is_read_for_equity_alone_unless_the_plugin_names_more() -> None:
    fund = classed(ops.ASSET_CLASS_FUND)
    unnamed = market_day(Recorder("broker"), fund)
    assert not unnamed.fake.held and why_rejected(unnamed) == NOT_ITS_CLASS
    blank = market_day(Recorder("broker"), classed(ops.ASSET_CLASS_UNSPECIFIED))
    assert not blank.fake.held, "a record stating no class is not taken for equity"

    class Funds(Routed):
        ticker_asset_classes = (ops.ASSET_CLASS_EQUITY, ops.ASSET_CLASS_FUND)

    named = market_day(Recorder("broker"), fund, Funds)
    assert [o.symbol for o in named.fake.held.values()] == ["AAPL"]


def test_a_subclass_names_its_asset_classes_in_its_class() -> None:
    class Funds(ClassLevel):
        ticker_asset_classes = (ops.ASSET_CLASS_FUND,)

    class Rigged(Subclassed):
        def make(self) -> connectivity.Trader:
            trader = Funds(
                lambda: self.venue,
                now=testing.clock,
                sent=self.sent,
                enabled=self.enabled,
                scope=lambda: self.scope,
                watched=self.watched,
                market_zone=self.market_zone,
            )
            self.recorder.bind(trader)
            trader.started.set()
            return trader

    rig = market_day(Recorder("broker"), classed(ops.ASSET_CLASS_FUND), Rigged)
    assert [o.symbol for o in rig.fake.held.values()] == ["AAPL"]
    equity = market_day(Recorder("broker"), classed(ops.ASSET_CLASS_EQUITY), Rigged)
    assert not equity.fake.held, "its classes replace the default"


# ── The poll's error, and each account's trading instruction, shown ──


class Unauthorised(FakeVenue):
    """A broker refusing every read of an account's orders."""

    def orders(self, code: str) -> tuple[list[VenueOrder], str]:
        raise VenueRefused("401", "Unauthorized", self.keep("refused", {}))


def test_a_refused_read_of_the_orders_is_the_error_shown() -> None:
    rig = Rig(Recorder("broker"), broker=Unauthorised(Rig.code))
    run(rig.trader.poll())
    assert rig.trader.shown.error == "401 Unauthorized"
    assert rig.trader.shown.last_poll is not None
    read = connectivity.trading_read(rig.trader, [], "Paper")
    assert read.error == "401 Unauthorized"


def test_the_trading_page_shows_the_error_beside_the_orders_last_read() -> None:
    rig = Rig(Recorder("broker"), broker=Unauthorised(Rig.code))
    run(rig.trader.poll())
    pages = meridian.Pages("Fake broker", kit="0.12.0")

    @pages.page("/admin/connections", "Trading", levels="admin",
                answers=connectivity.TradingRead, name="read_trading")  # fmt: skip
    def trading(request: meridian.Request) -> meridian.Response:
        read = connectivity.trading_read(rig.trader, [], "Paper")
        return pages.answer("meridian/roles/connectivity/trading.html", read, venue="Fake")

    shown = PageClient(pages).get("/admin/connections", "admin").text
    assert '<th scope="row">Last error</th>' not in shown, "no row of its own"
    (row,) = [r for r in shown.split("<tr>") if "Orders last read</th>" in r]
    assert "401 Unauthorized" in row


def instructed(rig: Rig, value: Any, **target: Any) -> None:
    """A trading instruction on `target` (an account, by default this
    instance), heard."""
    aimed = ops.TradingInstructionTarget(**(target or {"instance_id": rig.instance}))
    instruction = ops.TradingInstruction(
        target=aimed, value=value, entry=ops.EntryMeta(entry_id="ENT-1")
    )
    rig.recorder.answer(
        "TradingInstructionChanged",
        lambda _: ops.TradingInstructionChangedEvent(instruction=instruction),
    )
    run(
        rig.recorder._hear(
            {"TradingInstructionChanged": rig.trader.on_trading_instruction_changed}
        )
    )


def shown_instructions(rig: Rig) -> list[str]:
    accounts = connectivity.trading_read(rig.trader, [], "Paper").accounts
    return [a.trading_instruction for a in accounts]


def test_each_account_shows_the_trading_instruction_in_force() -> None:
    rig = Rig(Recorder("broker"))
    run(rig.poll())
    assert shown_instructions(rig) == ["active"]
    instructed(rig, ops.TRADING_INSTRUCTION_VALUE_PAUSE)
    assert shown_instructions(rig) == ["pause"]
    instructed(rig, ops.TRADING_INSTRUCTION_VALUE_STOP, account_id=testing.ACCOUNT)
    assert shown_instructions(rig) == ["stop"], "a stop binds before a pause"
    instructed(rig, ops.TRADING_INSTRUCTION_VALUE_ACTIVE, account_id=testing.ACCOUNT)
    instructed(rig, ops.TRADING_INSTRUCTION_VALUE_ACTIVE)
    assert shown_instructions(rig) == ["active"]
    instructed(rig, ops.TRADING_INSTRUCTION_VALUE_STOP, account_id="ACC-ANOTHER")
    assert shown_instructions(rig) == ["active"], "another account's stop binds none here"
    assert connectivity.trading_read(None, [], "Live").accounts == []


def test_the_trading_page_shows_an_accounts_instruction_in_its_trading_cell() -> None:
    rig = Rig(Recorder("broker"))
    run(rig.poll())
    pages = meridian.Pages("Fake broker", kit="0.12.0")

    @pages.page("/admin/connections", "Trading", levels="admin",
                answers=connectivity.TradingRead, name="read_trading")  # fmt: skip
    def trading(request: meridian.Request) -> meridian.Response:
        read = connectivity.trading_read(rig.trader, [], "Paper")
        return pages.answer("meridian/roles/connectivity/trading.html", read, venue="Fake")

    client = PageClient(pages)

    def account_row() -> str:
        (row,) = [r for r in client.get("/admin/connections", "admin").text.split("<tr>")
                  if "<code>ACC-NUMBER-1</code>" in r]  # fmt: skip
        return row

    row = account_row()
    assert "Enabled" in row and "badge" not in row, "an active account shows no badge"
    data = client.call_tool("read_trading", level="admin").data
    assert data["accounts"][0]["trading_instruction"] == "active"
    instructed(rig, ops.TRADING_INSTRUCTION_VALUE_PAUSE)
    row = account_row()
    assert "Enabled" in row and ">Pause<" in row
    data = client.call_tool("read_trading", level="admin").data
    assert data["accounts"][0]["trading_instruction"] == "pause"
