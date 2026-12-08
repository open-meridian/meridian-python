"""A listing named by its ticker alone (0.38.2): a record the platform
minted names its listing by `ticker` under the listing venue -- its venue
master ID, or its ISO 10383 MIC -- and holds no `symbol`. The connectivity
role's `Trader` and the data role's listings `Feed` read such a ticker only
under a venue the plugin lists in code (`ticker_venues`), each by its venue
master ID or its MIC, in the order the plugin prefers them. A plugin that
lists none reads no ticker, as before.

A ticker is read only while it is valid: from its `valid_from_ns` and
before its `valid_until_ns`, where either is set. Under the first listed
venue the record holds one under, two different tickers valid at once name
no listing: which one the venue trades is not the record's to say. A MIC,
the plugin's or the record's, is asked of the venue master (`ResolveVenue`)
and its venue master ID kept for an hour; one the deployment does not hold
names no venue, and is asked again the next time.
"""

from __future__ import annotations

import inspect
import logging
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from ..plugin.v1 import operations_pb2 as ops

__all__ = ["Ticker", "TickerVenues", "spelled_by"]

log = logging.getLogger("meridian.roles")

#: A venue master ID's prefix; anything else a venue is named by here is a MIC.
VENUE_ID = "VEN-"
#: The scheme a MIC is stated under.
MIC = "iso10383"
#: A MIC's venue master ID is asked again after this long.
VENUE_AGE_NS = 3600 * 1_000_000_000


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

    def __bool__(self) -> bool:
        return bool(self.value)

    def covers(self, from_ns: int, until_ns: int) -> bool:
        """Whether it names its record over the whole of `[from_ns, until_ns)`."""
        if self.valid_from_ns and from_ns < self.valid_from_ns:
            return False
        return not (self.valid_until_ns and until_ns > self.valid_until_ns)


class TickerVenues:
    """The venues a plugin's connection routes to, or its source serves,
    as the plugin listed them, each a venue master ID or a MIC."""

    def __init__(self, listed: Iterable[str] = ()) -> None:
        if isinstance(listed, str):
            listed = (listed,)
        #: As the plugin listed them, its preferred first; none, none read.
        self.listed: tuple[str, ...] = tuple(
            dict.fromkeys(v.strip() for v in listed if v.strip())
        )
        #: Each MIC's venue master ID, and when the venue master answered it.
        self._ids: dict[str, tuple[str, int]] = {}

    def __bool__(self) -> bool:
        return bool(self.listed)

    def __iter__(self) -> Iterator[str]:
        return iter(self.listed)

    async def ticker(self, role: Any, record: ops.InstrumentRecord, at_ns: int) -> Ticker:
        """The record's ticker valid at `at_ns` under the first listed venue
        it holds one under; none where it holds none, holds two different
        ones there, or the plugin lists no venue. The venue master failing
        raises, as any of the role's reads."""
        held = [
            i
            for i in record.identifiers
            if i.scheme == "ticker" and i.value and i.source and _valid(i, at_ns)
        ]
        if not self.listed or not held:
            return Ticker()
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
            return Ticker(str(first.value), listed, first.valid_from_ns, first.valid_until_ns)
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


def spelled_by(hook: Callable[[str, str], Any] | None, found: Ticker) -> tuple[str, str]:
    """A ticker as the plugin's `symbol_of_ticker(ticker, venue)` spells it
    for its broker, else as it is; and why none where none. A hook that
    raises, or answers anything but a string holding a symbol -- an async
    hook's awaitable too -- gives none, and never raises here."""
    if hook is None:
        return found.value, ""
    try:
        said = hook(found.value, found.venue)
    except Exception as failed:  # noqa: BLE001 - the plugin's hook, said
        log.warning("symbol_of_ticker failed on the ticker %s: %r", found.value, failed)
        return (
            "",
            f"symbol_of_ticker failed on the ticker {found.value}: {type(failed).__name__}",
        )
    if inspect.iscoroutine(said):
        said.close()
    if not isinstance(said, str) or not said.strip():
        return "", f"symbol_of_ticker gave no symbol for the ticker {found.value}"
    return said, ""


def _valid(identifier: ops.Identifier, at_ns: int) -> bool:
    """Whether an identifier names its record at `at_ns`: unset bounds are
    open."""
    if identifier.valid_from_ns and at_ns < identifier.valid_from_ns:
        return False
    return not (identifier.valid_until_ns and at_ns >= identifier.valid_until_ns)
