"""The symbol a connectivity `Trader` sends a placement under (0.39.0): only
the symbol the instrument's record holds under the plugin's source, valid at
the send. Where the record holds none, the plugin may look its ticker up at
the broker (`listed_symbols`): one row equal to the ticker, on the record's
listing venue, is resolved onto the record, and the record is read again;
only what it then holds is sent. Every other outcome is a refusal with
nothing sent, in one of seven sentences. And the listings `Feed` no longer
records a symbol under its own source from another source's. FAKES ONLY."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from meridian import suites
from meridian.errors import MeridianError
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import _tickers, connectivity
from meridian.roles.connectivity import ListedSymbol, Sent, testing
from meridian.suites import Recorder, meets_minimum
from test_connectivity_trader import (
    NASDAQ,
    NOW_NS,
    SECOND,
    Core,
    Rig,
    Routed,
    ticker_placement,
    ticker_record,
    why_rejected,
)
from test_listings import ARCA, QQQ, ticker_lake, ticker_only

#: The made-up broker's source, as its `Venue` names it.
SOURCE = "fakeb"
#: The rigs' send time is NOW_NS; one nanosecond after is not yet.
LATER = NOW_NS + 1


def run(work: Any) -> Any:
    import asyncio

    return asyncio.run(work)


def symbol(value: str, source: str = SOURCE, **dated: int) -> ops.Identifier:
    return ops.Identifier(scheme="symbol", value=value, source=source, **dated)


def lists(*rows: tuple[str, str]) -> Any:
    """A `listed_symbols` hook answering `rows`, each (symbol, venue), and
    keeping what it was asked."""
    asked: list[tuple[str, str]] = []

    def listed(ticker: str, venue: str) -> list[ListedSymbol]:
        asked.append((ticker, venue))
        return [ListedSymbol(s, v) for s, v in rows]

    listed.asked = asked  # type: ignore[attr-defined]
    return listed


def placed(core_record: ops.InstrumentRecord, hook: Any = None, *, joins: bool = True,
           kind: type[Rig] = Routed, venues: Any = None, answer: Any = None,
           meanwhile: Any = None, recorder: Recorder | None = None,
           **rig: Any) -> tuple[Rig, Core, Recorder]:  # fmt: skip
    """A market day placement for the record, heard by a Trader whose
    `listed_symbols` is `hook`; the venue master answering `venues`, and
    core's resolve `answer` where given."""
    recorder = recorder or Recorder("broker")

    class Looked(kind):  # type: ignore[valid-type,misc]
        listed_symbols = staticmethod(hook) if hook is not None else None

    made = Looked(recorder, **rig)
    core = Core(recorder, core_record, joins=joins)
    core.answer, core.meanwhile = answer, meanwhile
    if venues is not None:
        recorder.answer("ResolveVenue", venues)
    held = made.placement(tif=ops.TIME_IN_FORCE_DAY)
    made.holds(held, order_type=ops.ORDER_TYPE_MARKET)
    run(made.hear(held))
    return made, core, recorder


def sent(rig: Rig) -> list[str]:
    return [o.symbol for o in rig.fake.held.values()]


def refused(rig: Rig, recorder: Recorder) -> str:
    """The refusal's reason, asserting nothing was sent."""
    (rejected,) = recorder.on("ReportPlacement")
    assert rejected.rejection_reason == ops.REJECTION_REASON_UNSUPPORTED
    assert not [a for a in rig.fake.asked if a[0] == "place"], "nothing sent"
    return why_rejected(rig)


#: The seven sentences, with the source, the ticker and the symbol filled in.
NONE_EQUAL = (
    "the instrument's record holds no symbol under fakeb, "
    "and fakeb lists no symbol equal to its ticker {}"
)
SEVERAL = (
    "the instrument's record holds no symbol under fakeb, "
    "and fakeb lists more than one symbol equal to its ticker {}"
)
NOT_REACHED = (
    "the instrument's record holds no symbol under fakeb, "
    "and fakeb was not reached to look up its ticker {}"
)
AMBIGUOUS = (
    "the instrument's record holds no symbol under fakeb, and the symbol fakeb "
    "lists, {}, was not recorded: more than one record matches"
)
NOT_RECORDED = (
    "the instrument's record holds no symbol under fakeb, and the symbol fakeb "
    "lists, {}, was not recorded on it"
)
ENDED = "the instrument's record holds an ended symbol under fakeb and no current one"
TWO = "the instrument's record holds more than one symbol under fakeb"
#: Where it holds none and nothing is looked up.
NO_LOOKUP = "the instrument's record holds no symbol under fakeb to place it under"


# ── Only the record's value, valid at the send ──────────────────────────


def test_the_records_symbol_under_the_source_is_sent_and_no_other() -> None:
    record = testing.instrument("AAPL", SOURCE)
    record.identifiers.insert(0, symbol("AAPL.O", "other"))
    rig, core, _ = placed(record)
    assert sent(rig) == ["AAPL"]
    assert core.resolved == [], "held: nothing looked up or resolved"


def test_another_sources_symbol_is_never_sent() -> None:
    record = ticker_record("AAPL", NASDAQ)
    record.identifiers.append(symbol("AAPL.O", "other"))
    rig, core, recorder = placed(record)
    assert refused(rig, recorder) == NO_LOOKUP
    assert core.resolved == []


def test_a_symbol_not_yet_valid_or_no_longer_valid_at_the_send_is_not_sent() -> None:
    later = testing.instrument("AAPL", SOURCE)
    later.identifiers[0].valid_from_ns = LATER
    rig, _, recorder = placed(later)
    assert refused(rig, recorder) == NO_LOOKUP
    held = testing.instrument("AAPL", SOURCE)
    held.identifiers[0].valid_from_ns = NOW_NS
    held.identifiers[0].valid_until_ns = LATER
    rig, _, _ = placed(held)
    assert sent(rig) == ["AAPL"], "valid from the send, until after it"


def test_a_ticker_is_never_sent_as_it_is() -> None:
    rig, core, recorder = placed(ticker_record("AAPL", NASDAQ))
    assert refused(rig, recorder) == NO_LOOKUP, "no lookup hook: none sent"
    assert core.resolved == [] and recorder.on("ResolveVenue") == []


def test_the_lookups_symbol_is_recorded_then_sent_as_the_record_holds_it() -> None:
    hook = lists(("AAPL", NASDAQ))
    rig, core, recorder = placed(ticker_record("AAPL", NASDAQ), hook)
    assert hook.asked == [("AAPL", NASDAQ)], "the ticker, the venue as the plugin listed it"
    assert sent(rig) == ["AAPL"]
    (resolve,) = core.resolved
    assert [(i.scheme, i.value, i.source) for i in resolve.identifiers] == [
        ("ticker", "AAPL", NASDAQ), ("symbol", "AAPL", SOURCE),
    ]  # fmt: skip
    assert resolve.as_of_ns == NOW_NS, "the send time"
    assert not resolve.exchange_mic and not resolve.currency and not resolve.stated_currency
    assert not resolve.stated_asset_class and not resolve.stated_instrument_type
    assert not meets_minimum(resolve), "states nothing a record is minted from"


def test_the_resolve_carries_the_ticker_as_the_record_holds_it() -> None:
    def by_mic(params: Any) -> ops.ResolveVenueResult:
        (named,) = params.identifiers
        known = {"XNAS": NASDAQ}.get(named.value, "")
        return ops.ResolveVenueResult(found=bool(known), venue=ops.VenueRecord(venue_id=known))

    record = ticker_record("AAPL", "XNAS", valid_from_ns=NOW_NS - SECOND)
    rig, core, _ = placed(record, lists(("AAPL", "XNAS")), venues=by_mic)
    assert sent(rig) == ["AAPL"]
    (resolve,) = core.resolved
    (ticker,) = [i for i in resolve.identifiers if i.scheme == "ticker"]
    assert (ticker.value, ticker.source) == ("AAPL", "XNAS"), "copied from the record"


def test_an_async_lookup_is_awaited() -> None:
    async def listed(ticker: str, venue: str) -> list[ListedSymbol]:
        return [ListedSymbol("AAPL", NASDAQ)]

    rig, _, _ = placed(ticker_record("AAPL", NASDAQ), listed)
    assert sent(rig) == ["AAPL"]


# ── The seven refusals ───────────────────────────────────────────────────


def test_1_no_listed_symbol_equal_to_the_ticker_refuses() -> None:
    for rows in ((("BRK/B", NASDAQ),), (("BRK.B", "VEN-01OTHERVENUE0000000000000"),), ()):
        rig, core, recorder = placed(ticker_record("BRK.B", NASDAQ), lists(*rows))
        assert refused(rig, recorder) == NONE_EQUAL.format("BRK.B"), rows
        assert core.resolved == [], "equality, never a spelling"


def test_2_more_than_one_listed_symbol_equal_to_the_ticker_refuses() -> None:
    rig, core, recorder = placed(
        ticker_record("AAPL", NASDAQ),
        lists(("AAPL", NASDAQ), ("AAPL", "XNAS")),
        venues=lambda _: ops.ResolveVenueResult(
            found=True, venue=ops.VenueRecord(venue_id=NASDAQ)
        ),
    )
    assert refused(rig, recorder) == SEVERAL.format("AAPL")
    assert core.resolved == []


def test_3_a_lookup_not_reached_refuses() -> None:
    def down(ticker: str, venue: str) -> Any:
        raise ConnectionError("the broker did not answer")

    for hook in (down, lambda ticker, venue: "AAPL", lambda ticker, venue: [("AAPL", NASDAQ)]):
        rig, core, recorder = placed(ticker_record("AAPL", NASDAQ), hook)
        assert refused(rig, recorder) == NOT_REACHED.format("AAPL"), hook
        assert core.resolved == []


def test_4_an_ambiguous_resolve_refuses() -> None:
    ambiguous = ops.ResolveIdentifierResult(found=False, miss_reason=ops.MISS_REASON_AMBIGUOUS)
    rig, _, recorder = placed(
        ticker_record("AAPL", NASDAQ), lists(("AAPL", NASDAQ)), answer=lambda _: ambiguous
    )
    assert refused(rig, recorder) == AMBIGUOUS.format("AAPL")


def test_5_a_resolve_answered_found_with_nothing_joined_refuses() -> None:
    """A plugin holding connectivity alone: core answers its resolve read
    only, found, and joins nothing."""
    rig, core, recorder = placed(ticker_record("AAPL", NASDAQ), lists(("AAPL", NASDAQ)),
                                 joins=False)  # fmt: skip
    assert refused(rig, recorder) == NOT_RECORDED.format("AAPL")
    assert len(core.resolved) == 1, "no retry"


def test_5_a_resolve_that_fails_refuses() -> None:
    def down(_: Any) -> Any:
        raise MeridianError("the sidecar is unavailable")

    rig, _, recorder = placed(
        ticker_record("AAPL", NASDAQ), lists(("AAPL", NASDAQ)), answer=down
    )
    assert refused(rig, recorder) == NOT_RECORDED.format("AAPL")


def test_5_a_resolve_that_minted_refuses_and_says_so(caplog: pytest.LogCaptureFixture) -> None:
    minted = ops.ResolveIdentifierResult(found=True, instrument_id="LCL-MINTED", minted=True)
    with caplog.at_level(logging.WARNING):
        rig, _, recorder = placed(
            ticker_record("AAPL", NASDAQ), lists(("AAPL", NASDAQ)), answer=lambda _: minted
        )
    assert refused(rig, recorder) == NOT_RECORDED.format("AAPL")
    assert "LCL-MINTED" in caplog.text


def test_5_a_resolve_against_a_recorder_never_mints() -> None:
    """The suites' recorder mints a provisional record only for a resolve
    stating the minimum a record needs; the Trader's states none."""
    answered: list[ops.ResolveIdentifierResult] = []

    def ordinary(params: Any) -> ops.ResolveIdentifierResult:
        answered.append(suites._ordinary("ResolveIdentifier", params, 1, provisional=True))
        return answered[-1]

    rig, core, recorder = placed(
        ticker_record("AAPL", NASDAQ), lists(("AAPL", NASDAQ)), answer=ordinary
    )
    assert refused(rig, recorder) == NOT_RECORDED.format("AAPL")
    assert [a.minted for a in answered] == [False]
    assert not meets_minimum(core.resolved[0])


def test_6_an_ended_symbol_under_the_source_refuses_with_no_lookup() -> None:
    hook = lists(("AAPL", NASDAQ))
    for until in (NOW_NS, NOW_NS - SECOND):
        record = ticker_record("AAPL", NASDAQ)
        record.identifiers.append(symbol("AAPL.OLD", valid_until_ns=until))
        rig, core, recorder = placed(record, hook)
        assert refused(rig, recorder) == ENDED
        assert hook.asked == [] and core.resolved == [], "not looked up, not resolved"
        assert recorder.on("ResolveVenue") == []


def test_6_a_symbol_a_person_ended_equal_to_the_ticker_is_not_sent_again() -> None:
    hook = lists(("AAPL", NASDAQ))
    record = ticker_record("AAPL", NASDAQ)
    record.identifiers.append(symbol("AAPL", valid_until_ns=NOW_NS - SECOND))
    rig, core, recorder = placed(record, hook)
    assert refused(rig, recorder) == ENDED
    assert hook.asked == [] and core.resolved == []


def test_6_an_ended_symbol_under_another_source_is_not_this_sources() -> None:
    record = ticker_record("AAPL", NASDAQ)
    record.identifiers.append(symbol("AAPL", "other", valid_until_ns=NOW_NS - SECOND))
    rig, _, _ = placed(record, lists(("AAPL", NASDAQ)))
    assert sent(rig) == ["AAPL"]


def test_7_two_different_valid_symbols_under_the_source_refuse() -> None:
    record = testing.instrument("AAPL", SOURCE)
    record.identifiers.append(symbol("AAPL.X"))
    rig, core, recorder = placed(record, lists(("AAPL", NASDAQ)))
    assert refused(rig, recorder) == TWO
    assert core.resolved == []
    # The same value twice is one symbol.
    twice = testing.instrument("AAPL", SOURCE)
    twice.identifiers.append(symbol("AAPL"))
    rig, _, _ = placed(twice)
    assert sent(rig) == ["AAPL"]


def test_7_two_different_symbols_on_the_record_read_again_refuse() -> None:
    def person(record: ops.InstrumentRecord) -> None:
        record.identifiers.append(symbol("AAPL.P"))

    rig, _, recorder = placed(
        ticker_record("AAPL", NASDAQ), lists(("AAPL", NASDAQ)), meanwhile=person
    )
    assert refused(rig, recorder) == TWO


# ── A person's value, recorded meanwhile, is the one sent ───────────────


def test_a_persons_symbol_recorded_between_the_lookup_and_the_read_is_sent() -> None:
    def person(record: ops.InstrumentRecord) -> None:
        record.identifiers.append(symbol("AAPL.P"))

    rig, _, _ = placed(
        ticker_record("AAPL", NASDAQ), lists(("AAPL", NASDAQ)), joins=False, meanwhile=person
    )
    assert sent(rig) == ["AAPL.P"], "the record's value, never the lookup's"


# ── The symbol sent stays beside the order ──────────────────────────────


def test_the_symbol_sent_is_noted_beside_every_send(tmp_path: Path) -> None:
    file = tmp_path / "trading" / "sent.json"
    rig, _, _ = placed(testing.instrument("AAPL", SOURCE), sent=Sent(file))
    assert sent(rig) == ["AAPL"]
    pid = rig.placement().placement_id
    assert f"symbol:{pid}:AAPL" in Sent(file)


def test_a_working_order_keeps_its_symbol_after_a_persons_correction(tmp_path: Path) -> None:
    file = tmp_path / "trading" / "sent.json"
    rig, _, _ = placed(testing.instrument("AAPL", SOURCE), sent=Sent(file))
    assert sent(rig) == ["AAPL"]
    # A person corrects the record's symbol; the plugin restarts.
    corrected = testing.instrument("AAPL.N", SOURCE)
    again = Recorder("broker")
    restarted = Routed(again, sent=Sent(file), broker=rig.fake)
    Core(again, corrected)
    restarted.holds(
        ticker_placement(restarted, rig.placement().placement_id, "1"),
        order_type=ops.ORDER_TYPE_MARKET,
    )
    run(restarted.trader.start())
    (worked,) = restarted.trader.working.values()
    assert worked.symbol == "AAPL", "as it was sent, not as the record now says"


# ── The withdrawn hook ───────────────────────────────────────────────────


def test_symbol_of_ticker_is_accepted_never_called_and_warns_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    called: list[str] = []

    class Spelling(Routed):
        symbol_of_ticker = staticmethod(lambda ticker, venue: called.append(ticker) or ticker)

    with caplog.at_level(logging.WARNING):
        rig, _, recorder = placed(ticker_record("BRK.B", NASDAQ), kind=Spelling)
        placed(ticker_record("BRK.B", NASDAQ), kind=Spelling)
    assert refused(rig, recorder) == NO_LOOKUP
    assert called == []
    assert caplog.text.count("symbol_of_ticker") == 1


# ── The public reader ────────────────────────────────────────────────────


def test_symbol_of_reads_the_one_symbol_valid_at_a_time() -> None:
    record = testing.instrument("AAPL", SOURCE)
    record.identifiers.append(symbol("AAPL.O", "other"))
    assert connectivity.symbol_of(record, SOURCE, NOW_NS) == "AAPL"
    assert connectivity.symbol_of(record, "nobody", NOW_NS) == "", "another source's is not"
    record.identifiers[0].valid_until_ns = NOW_NS
    assert connectivity.symbol_of(record, SOURCE, NOW_NS) == "", "ended"
    two = testing.instrument("AAPL", SOURCE)
    two.identifiers.append(symbol("AAPL.X"))
    assert connectivity.symbol_of(two, SOURCE, NOW_NS) == "", "two different: none"
    assert _tickers.symbol_of is connectivity.symbol_of


# ── The listings Feed names another source's symbol, joins nothing ──────


async def test_the_feed_records_no_symbol_inferred_from_another_sources() -> None:
    record = ticker_only("QQQ", ARCA)
    record.identifiers.append(symbol("brk/b", "custodian"))
    feed, recorder = ticker_lake(record, ticker_venues=(ARCA,))
    assert await feed.symbol_of(QQQ) == "BRK.B", "named, in the source's spelling"
    assert recorder.on("ResolveIdentifier") == [], "nothing joined under its own source"
    assert recorder.on("ReportMissingInstrument") == []
    assert feed.products.symbols.get(QQQ) == "BRK.B", "held in memory"
