"""A broker's US equity listings in the lake (0.31.0; ruling 213):
`meridian.roles.data.listings`, generic over the broker, tested once here
against a made-up broker; Alpaca's and Tradier's plugins run their own
tests on it."""

from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from meridian import _durable
from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.receive import Heard
from meridian.roles.data import listings
from meridian.suites import Recorder

DAY = dt.date(2026, 10, 9)
#: 17:00 New York on DAY: its close is final.
EVENING = listings.close_of(DAY) + 3600 * listings.NS
SPY, QQQ = "INS-01J8XQ4M7K00000000000SPY", "INS-01J8XQ4M7K00000000000QQQ"


@dataclass(frozen=True)
class Bar:
    symbol: str
    business_date: dt.date
    close: Decimal | None
    open: Decimal | None = Decimal("570")
    high: Decimal | None = Decimal("575")
    low: Decimal | None = Decimal("569")
    volume: Decimal | None = Decimal("1000")
    vwap: Decimal | None = None
    trade_count: int | None = None
    raw_key: str = "daily/1"
    unconverted: tuple[Any, ...] = ()

    @property
    def row_key(self) -> str:
        return f"{self.symbol}:1d:{self.business_date.isoformat()}"

    @property
    def complete(self) -> bool:
        return self.close is not None and None not in (self.open, self.high, self.low)


@dataclass(frozen=True)
class Tick:
    symbol: str
    at_ns: int
    venue_code: str
    price: Decimal | None
    quantity: Decimal | None
    sequence: int
    raw_key: str = "stream/1"
    cancelled: bool = False
    unconverted: tuple[Any, ...] = ()

    @property
    def row_key(self) -> str:
        return f"{self.symbol}:t:{self.sequence}"


@dataclass
class Broker:
    bars: list[Bar] = field(default_factory=list)
    invalid: set[str] = field(default_factory=set)
    asked: list[tuple[str, ...]] = field(default_factory=list)

    def daily(self, symbols: Any, first: dt.date, last: dt.date) -> list[Any]:
        self.asked.append(tuple(symbols))
        return [b for b in self.bars if b.symbol in symbols]

    def live(self, symbols: Any) -> list[Any]:
        return []

    def quotes(self, symbols: Any) -> list[Any]:
        return []


@dataclass
class Historian(Broker):
    history: list[Tick] = field(default_factory=list)

    def trades(self, symbols: Any, start_ns: int, end_ns: int) -> list[Any]:
        return [
            t for t in self.history if t.symbol in symbols and start_ns <= t.at_ns <= end_ns
        ]


class Lake(listings.Feed):
    source_name = "brokerage"

    def attributes(self, stated: Any) -> listings.Attributes:
        return listings.Attributes(("odd_lot",), (True,) * 4, (True,) * 4)


class Sequenced(Lake):
    settles_declines = False

    def withdrawn_unrecorded(self, stated: Any) -> listings.Attributes | None:
        return None

    def sequence_of(self, stated: Any) -> int | None:
        return int(stated.sequence)


def lake(
    source: Any, kind: type[Lake] = Lake, tmp: Path | None = None
) -> tuple[Lake, Recorder]:
    recorder = Recorder("brokerage-1")
    made = recorder.bind(kind(source, listings.Listings(tmp), clock_ns=lambda: EVENING))
    made.products.put(SPY, "SPY")
    return made, recorder


def test_a_feed_names_its_source() -> None:
    try:
        listings.Feed(None)
    except TypeError as refused:
        assert "source_name" in str(refused)
    else:
        raise AssertionError("a feed naming no source was made")


def test_a_symbol_is_spelled_once_and_days_cut_at_new_yorks_close() -> None:
    assert [listings.spelled(s) for s in ("brk/b", "BRK-B", "SPY", "TOOLONGX")] == [
        "BRK.B",
        "BRK.B",
        "SPY",
        None,
    ]
    assert listings.new_york_date(listings.close_of(DAY)) == DAY
    assert listings.previous_close_of(DAY) == listings.close_of(DAY - dt.timedelta(days=1))


async def test_a_days_close_and_bar_are_recorded_final_under_the_records_key() -> None:
    feed, recorder = lake(Broker(bars=[Bar("SPY", DAY, Decimal("571.47"))]))
    await feed.daily([SPY], DAY, DAY)
    await feed.daily([SPY], DAY, DAY, data_type=listings.BAR)
    (prices,) = recorder.on("RecordPrices")
    (price,) = prices.prices
    assert price.meta.row_key == f"SPY:1d:2026-10-09@{SPY}"
    assert as_decimal(price.price.amount) == Decimal("571.47")
    published = [ops.SourceTimeKind.Name(t.kind) for t in price.meta.source_times]
    assert published == ["SOURCE_TIME_KIND_PUBLISHED"], "final past the close"
    assert len(recorder.on("RecordBars")) == 1


async def test_a_subject_with_no_symbol_is_declined_once_for_the_date() -> None:
    feed, recorder = lake(Broker())
    feed.reads_instruments = False
    for _ in range(2):
        await feed.daily([QQQ], DAY, DAY, want_id="WNT-1")
    (declined,) = recorder.on("DeclineWant")
    assert declined.reason == ops.UNANSWERED_REASON_NOT_COVERED


async def test_a_plugin_not_settling_declines_sends_each() -> None:
    feed, recorder = lake(Broker(), Sequenced)
    feed.reads_instruments = False
    for _ in range(2):
        await feed.daily([QQQ], DAY, DAY, want_id="WNT-1")
    assert len(recorder.on("DeclineWant")) == 2


async def test_a_symbol_the_source_cannot_take_is_declined_not_covered() -> None:
    feed, recorder = lake(Broker(invalid={"SPY"}))
    await feed.daily([SPY], DAY, DAY, want_id="WNT-1")
    (declined,) = recorder.on("DeclineWant")
    assert declined.reason == ops.UNANSWERED_REASON_NOT_COVERED


async def test_a_trade_withdrawn_unrecorded_is_sent_not_known_or_counted() -> None:
    gone = Tick("SPY", EVENING, "", Decimal("1"), Decimal("1"), 7, cancelled=True)
    feed, recorder = lake(Broker())
    # The trade it names as the lake holds it (0.36.2: its valid time kept).
    meta = ops.ObservationMeta(row_key=f"SPY:t:7@{SPY}", valid_from_ns=EVENING - 5)
    held = ops.Trade(meta=meta)
    recorder.answer("ListTrades", lambda _: ops.ListTradesResult(trades=[held]))
    row = await feed.trade_row(gone, SPY)
    assert row is not None and row.cancelled
    assert row.attributes is not None and row.attributes.consolidated is not None
    sequenced, _ = lake(Broker(), Sequenced)
    assert await sequenced.trade_row(gone, SPY) is None
    assert sequenced.counts[listings.TRADES].unmatched == 1


async def test_a_trade_carries_the_plugins_attributes_and_sequence() -> None:
    feed, _ = lake(Broker(), Sequenced)
    row = await feed.trade_row(Tick("SPY", EVENING, "", Decimal("571"), Decimal("5"), 42), SPY)
    assert row is not None and row.source_sequence == 42
    assert row.attributes is not None and row.attributes.characteristics == ["odd_lot"]


async def test_a_range_of_trades_is_read_only_from_a_source_with_history() -> None:
    def want() -> Heard[ops.ObservationsWantedEvent]:
        return Heard(
            row="ObservationsWanted",
            message=ops.ObservationsWantedEvent(
                want_id="WNT-T",
                dataset="brokerage-1:trades",
                data_type=listings.TRADE,
                subjects=[ops.SubjectRef(entity_id=SPY)],
                valid_from_ns=EVENING - 60 * listings.NS,
                valid_until_ns=EVENING,
            ),
        )

    streamed_only, recorder = lake(Broker())
    assert not streamed_only.reads_history
    await streamed_only.on_observations_wanted(want())
    (declined,) = recorder.on("DeclineWant")
    assert declined.reason == ops.UNANSWERED_REASON_NOT_COVERED
    tick = Tick("SPY", EVENING - listings.NS, "", Decimal("571"), Decimal("5"), 1)
    historian, recorder = lake(Historian(history=[tick]))
    assert historian.reads_history
    await historian.on_observations_wanted(want())
    (recorded,) = recorder.on("RecordTrades")
    assert len(recorded.trades) == 1


def test_the_listing_map_is_kept_in_storage(tmp_path: Path) -> None:
    kept = listings.Listings(tmp_path / "products.json")
    kept.put(SPY, "SPY")
    assert listings.Listings(tmp_path / "products.json").symbols == {SPY: "SPY"}


def test_the_listing_map_is_written_whole_and_synced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The map goes through meridian._durable.write_whole (PR #60 review): its
    data and its directory synced, under a temporary name of its own, so two
    holders in a takeover's lapse never share one `.partial` file."""
    synced: list[int] = []

    def fsync(handle: int) -> None:
        synced.append(handle)
        os.fsync(handle)

    monkeypatch.setattr(_durable, "os", SimpleNamespace(**{**vars(os), "fsync": fsync}))
    kept = listings.Listings(tmp_path / "products.json")
    kept.put(SPY, "SPY")
    assert len(synced) >= 2, "the map's data and its directory are each synced"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["products.json"]
    assert listings.Listings(tmp_path / "products.json").symbols == {SPY: "SPY"}


async def test_a_source_that_does_not_stream_streams_none() -> None:
    feed, _ = lake(Broker())
    feed.standing["WNT-S"] = listings.Standing(
        "WNT-S", (SPY,), (), 0, listings.LIVE, listings.QUOTE
    )
    assert feed.restream() == set() and feed.streamed == ["SPY"]
    feed.streaming = False
    feed.restream()
    assert feed.streamed == []


@dataclass(frozen=True)
class Said:
    symbol: str
    bid: Decimal
    ask: Decimal


async def test_a_message_heard_is_noted_as_the_streams_sign_of_life() -> None:
    """0.32.3: `heard` notes when the stream last spoke, a listing streamed or
    not; nothing is recorded until the pass's `flush`."""
    feed, recorder = lake(Broker())
    assert feed.alive_ns == 0
    await feed.heard([Said("QQQ", Decimal("1"), Decimal("2"))])
    assert feed.alive_ns == EVENING
    assert recorder.on("RecordLiveness") == []


async def test_a_pass_records_the_live_datasets_liveness_once_when_heard() -> None:
    """0.32.3: as `pairs.Feed` does, `flush` records the live dataset's
    liveness for its consolidated view (no venue) once a pass, when a message
    was heard since the last; a pass with nothing heard records none."""
    now = [EVENING]
    recorder = Recorder("brokerage-1")
    feed = recorder.bind(Lake(Broker(), listings.Listings(None), clock_ns=lambda: now[0]))
    await feed.flush()
    assert recorder.on("RecordLiveness") == [], "nothing heard yet"
    await feed.heard([])
    await feed.flush()
    await feed.flush()
    (once,) = recorder.on("RecordLiveness")
    (alive,) = once.liveness
    assert (alive.dataset, alive.venue_id, alive.alive_at_ns) == (
        "brokerage-1:live", "", EVENING,
    )  # fmt: skip
    now[0] += listings.NS
    await feed.heard([])
    await feed.flush()
    assert [r.liveness[0].alive_at_ns for r in recorder.on("RecordLiveness")] == [
        EVENING, EVENING + listings.NS,
    ]  # fmt: skip


# ── A record named by its ticker alone ──────────────────────────────────

#: The listing venue's master ID, as the platform names a listing.
ARCA = "VEN-01M5XZVVMW5WSASNRRYCFJ0ARC"


def ticker_lake(
    record: ops.InstrumentRecord,
    *,
    clock: Any = None,
    products: listings.Listings | None = None,
    kind: type[Lake] = Lake,
    **routed: Any,
) -> tuple[Lake, Recorder]:
    """A feed listing the venues its source serves (`ticker_venues`), the
    deployment answering `record` for any instrument."""
    recorder = Recorder("brokerage-1")
    made = recorder.bind(
        kind(
            Broker(),
            products or listings.Listings(None),
            clock_ns=clock or (lambda: EVENING),
            **routed,
        )
    )
    recorder.answer(
        "ResolveInstrument",
        lambda _: ops.ResolveInstrumentResult(found=True, instrument=record),
    )
    return made, recorder


def ticker_only(ticker: str, venue: str, **dated: int) -> ops.InstrumentRecord:
    return ops.InstrumentRecord(
        instrument_id=QQQ,
        currency="USD",
        asset_class=ops.ASSET_CLASS_EQUITY,
        identifiers=[ops.Identifier(scheme="ticker", value=ticker, source=venue, **dated)],
    )


async def test_a_ticker_under_a_listed_venue_names_the_listing() -> None:
    feed, recorder = ticker_lake(ticker_only("brk/b", ARCA), ticker_venues=(ARCA,))
    assert await feed.symbol_of(QQQ) == "BRK.B", "in the source's one spelling"
    assert recorder.on("ResolveIdentifier") == [], "a ticker is the platform's, not joined"


async def test_a_ticker_under_a_venue_not_listed_names_none() -> None:
    feed, _ = ticker_lake(
        ticker_only("QQQ", "VEN-01OTHERVENUE0000000000000"), ticker_venues=(ARCA,)
    )
    assert await feed.symbol_of(QQQ) is None


async def test_a_feed_listing_no_venue_reads_no_ticker() -> None:
    feed, recorder = ticker_lake(ticker_only("QQQ", ARCA), ticker_venues=())
    assert await feed.symbol_of(QQQ) is None
    assert recorder.on("ResolveVenue") == []


async def test_a_ticker_names_its_listing_only_while_valid() -> None:
    at = [EVENING]
    feed, _ = ticker_lake(
        ticker_only("QQQ", ARCA, valid_until_ns=EVENING + 1),
        clock=lambda: at[0],
        ticker_venues=(ARCA,),
    )
    feed.standing["WNT-1"] = listings.Standing("WNT-1", (QQQ,), (), EVENING)
    assert await feed.symbol_of(QQQ) == "QQQ"
    assert feed.streamed_subjects("QQQ") == [QQQ]
    at[0] = EVENING + 1
    assert feed.streamed_subjects("QQQ") == [], "streamed no more once it lapsed"
    assert await feed.symbol_of(QQQ) is None


async def test_a_ticker_named_listing_is_not_kept_in_storage(tmp_path: Path) -> None:
    products = listings.Listings(tmp_path / "products.json")
    feed, _ = ticker_lake(ticker_only("QQQ", ARCA), products=products, ticker_venues=(ARCA,))
    assert await feed.symbol_of(QQQ) == "QQQ"
    assert QQQ not in listings.Listings(tmp_path / "products.json").symbols
    unlisted, _ = ticker_lake(ticker_only("QQQ", ARCA), products=products, ticker_venues=())
    assert await unlisted.symbol_of(QQQ) is None, "a feed listing no venue serves none"


async def test_two_tickers_under_one_listed_venue_name_none() -> None:
    record = ticker_only("FB", ARCA)
    record.identifiers.append(ops.Identifier(scheme="ticker", value="META", source=ARCA))
    feed, _ = ticker_lake(record, ticker_venues=(ARCA,))
    assert await feed.symbol_of(QQQ) is None


async def test_a_want_outside_a_tickers_validity_is_declined_not_covered() -> None:
    since = listings.close_of(dt.date(2022, 1, 3))
    feed, recorder = ticker_lake(
        ticker_only("QQQ", ARCA, valid_from_ns=since), ticker_venues=(ARCA,)
    )
    broker = feed.source
    await feed.daily([QQQ], dt.date(2019, 1, 2), dt.date(2019, 1, 2), want_id="WNT-1")
    (declined,) = recorder.on("DeclineWant")
    assert declined.reason == ops.UNANSWERED_REASON_NOT_COVERED
    assert broker.asked == [], "the source is never asked under a ticker not yet valid"
    await feed.daily([QQQ], DAY, DAY, want_id="WNT-2")
    assert broker.asked == [("QQQ",)]


class Served(Lake):
    """A plugin's feed naming the venues its source serves in its class."""

    ticker_venues = (ARCA,)


async def test_a_feed_naming_its_venues_in_its_class_is_honoured() -> None:
    feed, _ = ticker_lake(ticker_only("QQQ", ARCA), kind=Served)
    assert await feed.symbol_of(QQQ) == "QQQ"
    given, _ = ticker_lake(ticker_only("QQQ", ARCA), kind=Served, ticker_venues=())
    assert await given.symbol_of(QQQ) is None, "an argument given overrides the class"


async def test_an_option_records_ticker_names_no_listing() -> None:
    record = ticker_only("QQQ", ARCA)
    record.asset_class = ops.ASSET_CLASS_DERIVATIVE
    feed, _ = ticker_lake(record, ticker_venues=(ARCA,))
    assert await feed.symbol_of(QQQ) is None


async def test_a_funds_ticker_names_its_listing_where_the_feed_names_the_class() -> None:
    record = ticker_only("QQQ", ARCA)
    record.asset_class = ops.ASSET_CLASS_FUND
    unnamed, _ = ticker_lake(record, ticker_venues=(ARCA,))
    assert await unnamed.symbol_of(QQQ) is None, "equity alone, unless the feed says"
    named, _ = ticker_lake(
        record,
        ticker_venues=(ARCA,),
        ticker_asset_classes=(ops.ASSET_CLASS_EQUITY, ops.ASSET_CLASS_FUND),
    )
    assert await named.symbol_of(QQQ) == "QQQ"
