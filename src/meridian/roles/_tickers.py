"""A listing named by its ticker alone (0.38.2): a record the platform
minted names its listing by `ticker` under the listing venue -- its venue
master ID, or its ISO 10383 MIC -- and holds no `symbol`. The connectivity
role's `Trader` and the data role's listings `Feed` read such a ticker only
under a venue the plugin lists in code (`ticker_venues`), each by its venue
master ID or its MIC, in the order the plugin prefers them. A plugin that
lists none reads no ticker, as before. From 0.39.0 a ticker is read only for
a record of an asset class the plugin names (`ticker_asset_classes`), equity
alone unless it names its own.

A ticker is read only while it is valid: from its `valid_from_ns` and
before its `valid_until_ns`, where either is set. Under the first listed
venue the record holds one under, two different tickers valid at once name
no listing: which one the venue trades is not the record's to say. A MIC,
the plugin's or the record's, is asked of the venue master (`ResolveVenue`)
and its venue master ID kept for an hour; one the deployment does not hold
names no venue, and is asked again the next time.

Here too, each role's handling of a record's symbol around its ticker: the
`Trader`'s symbol a placement is sent under, noted beside its send, and
its venue's symbol on a fill; the `Feed`'s listing a subject is, in its
source's spelling, and the listings named by their ticker it holds.

From 0.39.0 the `Trader` sends only the `symbol` a record holds under its
venue's source, valid at the send. Where the record holds none there, and
none has ended, its ticker is looked up at the broker (`listed_symbols`):
the one row equal to it, on the record's listing venue, is resolved beside
the ticker, and the record read again. A plugin holding only the
connectivity role records no symbol by that resolve; a person records it.
The `Feed` names a listing by another source's symbol in memory, and
records nothing under its own source from it.
"""

from __future__ import annotations

import contextlib
import inspect
import logging
import re
from collections.abc import Awaitable, Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from typing import Any

from ..errors import NotGranted
from ..plugin.v1 import operations_pb2 as ops

__all__ = ["SYMBOL", "ListedSymbol", "Ticker", "TickerVenues", "spelled", "symbol_of"]

log = logging.getLogger("meridian.roles")
#: The roles' own logs, which their handling below writes to as before.
trading_log = logging.getLogger("meridian.roles.connectivity")
listings_log = logging.getLogger("meridian.roles.data.listings")

#: A venue master ID's prefix; anything else a venue is named by here is a MIC.
VENUE_ID = "VEN-"
#: The scheme a MIC is stated under.
MIC = "iso10383"
#: A MIC's venue master ID is asked again after this long.
VENUE_AGE_NS = 3600 * 1_000_000_000
#: Why a record names no symbol under a source (`{}`) to send: two
#: different ones valid at once; an ended one and none current.
TWO = "the instrument's record holds more than one symbol under {}"
ENDED = "the instrument's record holds an ended symbol under {} and no current one"
#: A US listing's symbol in its one spelling: `BRK.B`.
SYMBOL = re.compile(r"[A-Z][A-Z0-9]{0,5}(?:\.[A-Z0-9]{1,4})?")


@dataclass(frozen=True)
class Ticker:
    """A record's ticker under a listed venue, with the venue as the plugin
    listed it and the moments it is valid between (0 for open); or, with no
    `value`, why none was read, where there is more to say than none held."""

    value: str = ""
    venue: str = ""
    valid_from_ns: int = 0
    valid_until_ns: int = 0
    why: str = ""
    #: The source the record holds it under, as it holds it (0.39.0).
    source: str = ""

    def __bool__(self) -> bool:
        return bool(self.value)

    def covers(self, from_ns: int, until_ns: int) -> bool:
        """Whether it names its record over the whole of `[from_ns, until_ns)`."""
        if self.valid_from_ns and from_ns < self.valid_from_ns:
            return False
        return not (self.valid_until_ns and until_ns > self.valid_until_ns)


@dataclass(frozen=True)
class ListedSymbol:
    """A row the broker lists for a ticker asked (`listed_symbols`): its
    symbol, and the exchange it lists it on, a MIC or a venue master ID."""

    symbol: str
    venue: str


class TickerVenues:
    """The venues a plugin's connection routes to, or its source serves,
    as the plugin listed them, each a venue master ID or a MIC; and the
    asset classes it reads their tickers for."""

    def __init__(
        self, listed: Iterable[str] = (), classes: Iterable[int] = (ops.ASSET_CLASS_EQUITY,)
    ) -> None:
        if isinstance(listed, str):
            listed = (listed,)
        #: As the plugin listed them, its preferred first; none, none read.
        self.listed: tuple[str, ...] = tuple(
            dict.fromkeys(v.strip() for v in listed if v.strip())
        )
        #: The asset classes a record's ticker is read for.
        self.classes = frozenset(int(c) for c in classes)
        #: Each MIC's venue master ID, and when the venue master answered it.
        self._ids: dict[str, tuple[str, int]] = {}

    @classmethod
    def of(
        cls, role: Any, listed: Iterable[str] | None, classes: Iterable[int] | None
    ) -> TickerVenues:
        """A role's venues and classes: as given, else as its class names
        them (`ticker_venues`, `ticker_asset_classes`)."""
        kind = type(role)
        return cls(
            kind.ticker_venues if listed is None else listed,
            kind.ticker_asset_classes if classes is None else classes,
        )

    def __bool__(self) -> bool:
        return bool(self.listed)

    def __iter__(self) -> Iterator[str]:
        return iter(self.listed)

    async def ticker(self, role: Any, record: ops.InstrumentRecord, at_ns: int) -> Ticker:
        """The record's ticker valid at `at_ns` under the first listed venue
        it holds one under; none where it holds none, holds two different
        ones there, is of an asset class the plugin does not read tickers
        for, or the plugin lists no venue. The venue master failing raises,
        as any of the role's reads."""
        held = [
            i
            for i in record.identifiers
            if i.scheme == "ticker" and i.value and i.source and _valid(i, at_ns)
        ]
        if not self.listed or not held:
            return Ticker()
        if record.asset_class not in self.classes:
            return Ticker(why="the plugin reads no ticker for its asset class")
        for listed in self.listed:
            wanted = await self.venue_id(role, listed, at_ns)
            under = [
                each
                for each in held
                if each.source == listed
                or (wanted and await self.venue_id(role, each.source, at_ns) == wanted)
            ]
            if not under:
                continue
            if len({str(each.value) for each in under}) > 1:
                return Ticker(venue=listed, why=f"more than one ticker under {listed}")
            first = under[0]
            return Ticker(
                str(first.value), listed, first.valid_from_ns, first.valid_until_ns,
                source=str(first.source),
            )  # fmt: skip
        return Ticker()

    async def venue_id(self, role: Any, venue: str, at_ns: int) -> str:
        """The venue master ID a venue is named by: itself, where it is one;
        a MIC's as the venue master answers it; "" where it holds none."""
        if venue.startswith(VENUE_ID):
            return venue
        known = self._ids.get(venue)
        if known is not None and 0 <= at_ns - known[1] < VENUE_AGE_NS:
            return known[0]
        found = await role.resolve_venue(
            identifiers=[ops.Identifier(scheme=MIC, value=venue)], as_of_ns=at_ns
        )
        venue_id = str(found.venue.venue_id) if found.found else ""
        if venue_id:
            self._ids[venue] = (venue_id, at_ns)
        else:
            self._ids.pop(venue, None)
        return venue_id


def _valid(identifier: ops.Identifier, at_ns: int) -> bool:
    """Whether an identifier names its record at `at_ns`: unset bounds are
    open."""
    if identifier.valid_from_ns and at_ns < identifier.valid_from_ns:
        return False
    return not (identifier.valid_until_ns and at_ns >= identifier.valid_until_ns)


def spelled(symbol: str) -> str | None:
    """The listing in its one spelling (`BRK.B`), from a symbol in any of the
    usual spellings (`BRK.B`, `BRK/B`, `BRK-B`, `brk.b`), or None where it
    is not a US listing's symbol."""
    candidate = symbol.strip().upper().replace("/", ".").replace("-", ".")
    return candidate if SYMBOL.fullmatch(candidate) else None


# ── The connectivity role's Trader: the symbol a placement is sent under ──


def _held(record: ops.InstrumentRecord, source: str, at_ns: int) -> tuple[str, str]:
    """The record's `symbol` under `source` valid at `at_ns`, and why none
    where there is more to say than none held: two different ones valid at
    once, or an ended one and none current."""
    under = [
        i for i in record.identifiers if i.scheme == "symbol" and i.value and i.source == source
    ]
    valid = {str(i.value) for i in under if _valid(i, at_ns)}
    if len(valid) > 1:
        return "", TWO.format(source)
    if valid:
        return valid.pop(), ""
    if any(i.valid_until_ns and i.valid_until_ns <= at_ns for i in under):
        return "", ENDED.format(source)
    return "", ""


def symbol_of(record: ops.InstrumentRecord, source: str, at_ns: int) -> str:
    """The symbol the venue names an instrument by at `at_ns`: the one
    `symbol` its record holds under the venue's `source`, valid then; ""
    for none, or for two different ones (0.39.0: another source's symbol
    is not the venue's, and the time is the send's)."""
    return _held(record, source, at_ns)[0]


def _hooks(role: Any, symbol_of_ticker: Any, listed_symbols: Any) -> None:
    """A `Trader`'s hooks as given: `listed_symbols` kept; `symbol_of_ticker`
    accepted, never called, and said once in the log for each class."""
    if listed_symbols is not None:
        role.listed_symbols = listed_symbols
    if symbol_of_ticker is not None:
        role.symbol_of_ticker = symbol_of_ticker
    kind = type(role)
    if role.symbol_of_ticker is not None and kind not in _WITHDRAWN:
        _WITHDRAWN.add(kind)
        trading_log.warning(
            "%s: symbol_of_ticker is no longer called; a record's ticker is looked "
            "up by listed_symbols",
            kind.__name__,
        )


#: The `Trader` classes `symbol_of_ticker` was said for.
_WITHDRAWN: set[type] = set()


async def _symbol(role: Any, record: ops.InstrumentRecord, source: str) -> tuple[str, str]:
    """The symbol a `Trader` places a record under at its venue's `source`,
    and why none where none. Only a `symbol` the record holds under the
    source, valid at the send, is sent (`_held`). Where it holds none, and
    none ended, its ticker under a venue its connection routes to is looked
    up (`_looked_up`) and the one equal row recorded (`_recorded`). Never
    raises."""
    at_ns = role._clock_ns()
    symbol, why = _held(record, source, at_ns)
    if symbol or why:
        return symbol, why
    held = f"the instrument's record holds no symbol under {source}"
    hook = role.listed_symbols
    if hook is None or not role._tickers:
        return "", f"{held} to place it under"
    try:
        found = await role._tickers.ticker(role, record, at_ns)
    except Exception as failed:  # noqa: BLE001 - the venue master's failure, said
        trading_log.warning("a ticker's venue was not read: %s", failed)
        found = Ticker(why="the venue master was not reached to read its ticker")
    if not found:
        why = found.why or "no ticker under a venue this connection routes to"
        return "", f"{held}, and {why}"
    symbol, why = await _looked_up(role, hook, found, source, at_ns)
    if not symbol:
        return "", f"{held}, and {why}"
    return await _recorded(role, record, found, symbol, source, at_ns)


async def _looked_up(
    role: Any, hook: Callable[[str, str], Any], found: Ticker, source: str, at_ns: int
) -> tuple[str, str]:
    """The one row the broker lists equal to the record's ticker, on its
    listing venue, by the plugin's `listed_symbols(ticker, venue)`, sync
    or async; else why none. Equality, never a spelling. A hook that raises,
    or answers anything but `ListedSymbol` rows, was not reached: it and
    what it did go to the log."""
    ticker = found.value
    try:
        said = hook(ticker, found.venue)
        if inspect.isawaitable(said):
            said = await said
        rows = set(said)
        if not all(isinstance(row, ListedSymbol) for row in rows):
            raise TypeError(f"not ListedSymbol rows: {said!r}")
    except Exception as failed:  # noqa: BLE001 - the plugin's hook, said
        trading_log.warning("listed_symbols failed on the ticker %s: %r", ticker, failed)
        return "", f"{source} was not reached to look up its ticker {ticker}"
    try:
        wanted = await role._tickers.venue_id(role, found.venue, at_ns)
        equal = [
            row
            for row in rows
            if row.symbol == ticker
            and (
                row.venue == found.venue
                or bool(
                    wanted and await role._tickers.venue_id(role, row.venue, at_ns) == wanted
                )
            )
        ]
    except Exception as failed:  # noqa: BLE001 - the venue master's failure, said
        trading_log.warning("a listed symbol's venue was not read: %s", failed)
        return "", "the venue master was not reached to read its ticker"
    if not equal:
        return "", f"{source} lists no symbol equal to its ticker {ticker}"
    if len(equal) > 1:
        return "", f"{source} lists more than one symbol equal to its ticker {ticker}"
    return equal[0].symbol, ""


async def _recorded(
    role: Any, record: ops.InstrumentRecord, found: Ticker, symbol: str, source: str, at_ns: int
) -> tuple[str, str]:
    """The listed `symbol` resolved beside the record's ticker, as the record
    holds it, and the record read again: what it then holds under `source`,
    valid at the send, is sent, never the lookup's value. A resolve that
    fails, mints, or joins nothing -- from an instance whose roles may not
    record it, or a write that met another -- sends none, and is not tried
    again until the next placement."""
    held = f"the instrument's record holds no symbol under {source}"
    none = f"{held}, and the symbol {source} lists, {symbol}, was not recorded on it"
    ticker = ops.Identifier(scheme="ticker", value=found.value, source=found.source)
    own = ops.Identifier(scheme="symbol", value=symbol, source=source)
    try:
        answer = await role.resolve_identifier(identifiers=[ticker, own], as_of_ns=at_ns)
    except Exception as failed:  # noqa: BLE001 - the resolve's failure, said
        trading_log.warning("the symbol %s was not resolved: %s", symbol, failed)
        return "", none
    if not answer.found and answer.miss_reason == ops.MISS_REASON_AMBIGUOUS:
        return "", (
            f"{held}, and the symbol {source} lists, {symbol}, "
            "was not recorded: more than one record matches"
        )
    if answer.minted:
        trading_log.warning(
            "the symbol %s resolved to %s, a record minted from an order: nothing sent",
            symbol,
            answer.instrument_id,
        )
        return "", none
    try:
        again = await role.resolve_instrument(instrument_id=record.instrument_id)
    except Exception as failed:  # noqa: BLE001 - the read's failure, said
        trading_log.warning("the record was not read again: %s", failed)
        return "", none
    value, why = _held(again.instrument, source, at_ns) if again.found else ("", "")
    return (value, why) if value or why == TWO.format(source) else ("", none)


def _noting(
    role: Any, pid: str, symbol: str, send: Callable[[], Awaitable[Any]]
) -> Callable[[], Awaitable[Any]]:
    """`send`, the symbol it sends under noted first in the `Trader`'s
    `Sent` where `symbol` is given: after the placement's own note
    (`place_once`), so a placement noted under two symbols was never sent.
    A note that fails is logged and the send goes on: worked again, it is
    named as its record names it."""

    async def noted() -> Any:
        if symbol:
            try:
                role._sent.note(_symbol_sent(pid, symbol))
            except OSError as failed:
                trading_log.warning(
                    "%s: the symbol it is sent under was not noted: %s", pid, failed
                )
            else:
                if role._noted is not None:
                    role._noted[pid] = symbol
        return await send()

    return noted


def _symbol_noted(role: Any, pid: str, found: ops.ResolveInstrumentResult, source: str) -> str:
    """The symbol a `Trader`'s placement was sent under: as noted beside its
    send (`_noting`), else, for a placement sent before 0.39.0 noted every
    send, its record's own now (`symbol_of`). The notes are read once a
    start, and again for a record holding no symbol of its own."""
    held = symbol_of(found.instrument, source, role._clock_ns()) if found.found else ""
    if role._noted is None or (not held and pid not in role._noted):
        role._noted = {}
        with contextlib.suppress(OSError):
            for name in role._sent:
                kind, _, rest = name.partition(":")
                placed, _, symbol = rest.partition(":")
                if kind == "symbol" and symbol:
                    role._noted[placed] = symbol
    noted: str = role._noted.get(pid) or held
    return noted


def _symbol_sent(placement_id: str, symbol: str) -> str:
    """The name a placement's symbol is noted under, beside its send: every
    send from 0.39.0, where 0.38.2 noted one its record did not hold."""
    return f"symbol:{placement_id}:{symbol}"


async def _symbol_filled(role: Any, source: str, worked: Any, said: str, at_ns: int) -> None:
    """The venue's symbol on a `Trader`'s fill, where it is not the symbol
    placed: resolved by the fill's time and reported missing where it names
    none of the deployment's records, once per symbol."""
    if not said or said == worked.symbol or said in worked.symbols:
        return
    worked.symbols.add(said)
    identifiers = [ops.Identifier(scheme="symbol", value=said, source=source)]
    found = await role.resolve_identifier(identifiers=identifiers, as_of_ns=at_ns)
    if found.found:
        if found.instrument_id != worked.instrument_id:
            trading_log.warning(
                "%s: filled under %s, which names %s, not the order's %s",
                worked.placement_id,
                said,
                found.instrument_id,
                worked.instrument_id,
            )
        return
    await role.report_missing_instrument(
        source=source,
        identifiers=identifiers,
        as_of_ns=at_ns,
        reason=found.miss_reason or ops.MISS_REASON_NOT_FOUND,
        observed_at_ns=role._clock_ns(),
    )


# ── The data role's listings Feed: the listing a subject is ──


async def _feed_symbol_of(
    feed: Any, entity_id: str, over: tuple[int, int] | None
) -> str | None:
    """The `Feed`'s `symbol_of`: the listing a subject is, in its source's
    spelling, by the symbols its record holds -- its own source's first --
    else its ticker; held in memory, never joined to the record."""
    known: str | None = feed.products.symbols.get(entity_id)
    if known:
        return known
    named = _named(feed, entity_id)
    if named is not None:
        return named.value if over is None or named.covers(*over) else None
    if not feed.reads_instruments:
        return None
    try:
        found = await feed.resolve_instrument(instrument_id=entity_id, as_of_ns=feed.clock_ns())
    except NotGranted:
        # A runtime from before the ruling of 2026-10-10 grants a data plugin no
        # read of what an instrument is (W3.6): a subject it did not
        # resolve itself is not one it can name to its source. Asked
        # once, and said on the Datasets page.
        listings_log.warning(
            "this data plugin may not read an instrument's record; serving its own"
        )
        feed.reads_instruments = False
        return None
    if not found.found:
        return None
    record = found.instrument
    if record.currency and record.currency != feed.currency:
        return None
    symbols = [i for i in record.identifiers if i.scheme == "symbol"]
    own = next((i for i in symbols if i.source == feed.source_name and spelled(i.value)), None)
    symbol: str
    if own is not None:
        symbol = spelled(own.value) or own.value
    else:
        other = next((i for i in symbols if spelled(i.value)), None)
        if other is None:
            return await _ticker_of(feed, entity_id, record, over)
        # Named in memory, never recorded under this source (0.39.0): its
        # record holds this source's symbol only as the source states it.
        symbol = spelled(other.value) or other.value
    feed.products.put(entity_id, symbol)
    return symbol


async def _ticker_of(
    feed: Any, entity_id: str, record: ops.InstrumentRecord, over: tuple[int, int] | None
) -> str | None:
    """A record holding no symbol: its ticker under a venue the source
    serves (`ticker_venues`), in the source's spelling, held in memory
    with when it is valid (`_named`); None for none."""
    found = await feed._tickers.ticker(feed, record, feed.clock_ns())
    symbol = spelled(found.value) if found else None
    if symbol is None:
        return None
    named = replace(found, value=symbol)
    feed._by_ticker[entity_id] = named
    return symbol if over is None or named.covers(*over) else None


def _named(feed: Any, entity_id: str) -> Ticker | None:
    """A listing a `Feed` named by its ticker, while the ticker is valid and
    the source lists venues; forgotten once it is not."""
    named: Ticker | None = feed._by_ticker.get(entity_id)
    if named is None:
        return None
    now = feed.clock_ns()
    if feed._tickers and named.covers(now, now + 1):
        return named
    del feed._by_ticker[entity_id]
    return None


def _listed(feed: Any, entity_id: str, over: tuple[int, int] | None = None) -> str:
    """The listing a `Feed`'s subject was named as, by its symbol or a ticker
    still valid (over `over`, where given); "" for none."""
    known: str | None = feed.products.symbols.get(entity_id)
    if known:
        return known
    named = _named(feed, entity_id)
    if named is None or (over is not None and not named.covers(*over)):
        return ""
    return named.value
