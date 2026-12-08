"""A listing named by its ticker alone (0.38.2): a record the platform
minted names its listing by `ticker` under the listing venue -- its venue
master ID, or its ISO 10383 MIC -- and holds no `symbol`. The connectivity
role's `Trader` and the data role's listings `Feed` read such a ticker only
under a venue the plugin lists in code (`ticker_venues`), each by its venue
master ID or its MIC, in the order the plugin prefers them. A plugin that
lists none reads no ticker, as before.

A ticker is read only while it is valid: from its `valid_from_ns` and
before its `valid_until_ns`, where either is set. A MIC, the plugin's or
the record's, is asked of the venue master once (`ResolveVenue`) and its
venue master ID kept; one the deployment does not hold names no venue, and
is asked again the next time.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ..plugin.v1 import operations_pb2 as ops

__all__ = ["TickerVenues"]

#: A venue master ID's prefix; anything else a venue is named by here is a MIC.
VENUE_ID = "VEN-"
#: The scheme a MIC is stated under.
MIC = "iso10383"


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
        #: Each MIC's venue master ID, as the venue master answered it.
        self._ids: dict[str, str] = {}

    def __bool__(self) -> bool:
        return bool(self.listed)

    async def ticker(
        self, role: Any, record: ops.InstrumentRecord, at_ns: int
    ) -> tuple[str, str] | None:
        """The record's ticker valid at `at_ns` under the first listed venue
        it holds one under, with that venue as the plugin listed it; None
        where it holds none, or the plugin lists no venue."""
        if not self.listed:
            return None
        held = [
            i
            for i in record.identifiers
            if i.scheme == "ticker" and i.value and i.source and _valid(i, at_ns)
        ]
        for listed in self.listed:
            for each in held:
                if each.source == listed:
                    return str(each.value), listed
            wanted = await self.venue_id(role, listed, at_ns)
            if not wanted:
                continue
            for each in held:
                if await self.venue_id(role, each.source, at_ns) == wanted:
                    return str(each.value), listed
        return None

    async def venue_id(self, role: Any, venue: str, at_ns: int) -> str:
        """The venue master ID a venue is named by: itself, where it is one;
        a MIC's as the venue master answers it; "" where it holds none."""
        if venue.startswith(VENUE_ID):
            return venue
        known = self._ids.get(venue)
        if known:
            return known
        found = await role.resolve_venue(
            identifiers=[ops.Identifier(scheme=MIC, value=venue)], as_of_ns=at_ns
        )
        venue_id = str(found.venue.venue_id) if found.found else ""
        if venue_id:
            self._ids[venue] = venue_id
        return venue_id


def _valid(identifier: ops.Identifier, at_ns: int) -> bool:
    """Whether an identifier names its record at `at_ns`: unset bounds are
    open."""
    if identifier.valid_from_ns and at_ns < identifier.valid_from_ns:
        return False
    return not (identifier.valid_until_ns and at_ns >= identifier.valid_until_ns)
