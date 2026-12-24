"""A connectivity plugin's whole work against one venue (0.30.0; sdk-contract/
the-sdk-carries-each-roles-common-logic; ruling 206): Alpaca's and Tradier's
plugins kept this byte for byte between them, in SnapTrade 0.16.0's shape; it
is the SDK's now, each plugin keeping only its broker's client and the
adapter that reads the broker's words into this module's (`Venue`).

    trader = connectivity.Trader(
        lambda: venue,                        # the plugin's adapter, or None until set up
        now=lambda: datetime.now(UTC), market_zone=ZoneInfo("America/New_York"),
        scope=lambda: scope,
        poll_seconds=lambda: 5.0,
    )
    meridian.run(declaration=DECLARATION, roles=[trader])   # the connectivity role (0.35)

What it sent, enabled and watched it reads from the plugin's storage on
start, once registered (`trading_files`): a shard's own folder is known only
then (0.37.0).

**What it does.** It hears each placement naming its own instance, and no
other's. For each queued one it reads the placement's order from the book
(ListOrders), the instrument's record (ResolveInstrument) for the symbol the
venue names it by, and places it at the venue in the account the placement's
venue account code names -- the code its `ems` mapped -- with the placement's
ID as the order's client order ID (`Asked.placement_id`). It reports what the
venue did in the contract's meanings (ReportPlacement) and every fill
(ReportExecution), each with the raw record it was converted from, which the
adapter keeps (`Venue.keep`).

**Rejections, never refusals.** What the venue or this plugin does not offer
for the account -- an account on which trading was never enabled (read-only
until the connectivity role's admin enables it, `Trader.enable`), an order
type or time in force its catalogue does not list, a strategy (the `ems`
works strategies), a change the venue does not make (`Venue.not_replaceable`),
an instrument with no symbol, a code the key reaches no account under -- is
the placement rejected `unsupported`, nothing sent. What the venue answered
with a refusal (`VenueRefused`) is `venue rejected`, its code and words as
reported; a status the adapter's mapping (`Venue.statuses`) does not know is
outcome unknown, `venue status not mapped`. A send never answered
(`VenueUnanswered`) is outcome unknown, `request unanswered`, and is resolved
by reading the account's orders for its client order ID, never by sending it
again: before every send the placement is noted in storage (`Sent`), so a
placement the book still holds queued after a restart is asked about, never
sent twice. An unknown outcome is said once per placement, and said
resolved (`outcome resolved`) once the venue's orders show what became of
it. An adapter raising anything else out of a send, a quote request, an
accept, a replace or a cancel is taken as one that did not answer: nothing
is raised on, and the page names it until the venue shows what became of it.
A cancel not answered is asked for again at each poll while its order works.

**Fills.** The account's orders are read on a poll, and, where the venue
streams its trade updates, each update handed on (`on_update`). Where the
venue states the fill (an update's `Fill`, or the order's last fill), it is
reported as stated (kind `venue reported`); otherwise it is inferred from the
two averages (kind `inferred`, exact where it divides, else rounded half-even
to `price_places`). Either way its ID is derived from the venue's order ID and
the filled quantity it brought the order to (`execution_id`), so a fill read
again is the same fill. Its trade date is the date its time falls on in the
listing market's zone (`market_zone`); its settlement date is the date read's
(ComputeDate), and where none is answered the fill waits, never sent with a
guessed date. A filled quantity that falls is the venue taking fills back:
each fill reported beyond it is busted (`bust_id`).

A fill or bust sent is kept until the book answers it, and sent again as it
was at the start of each poll, whatever the venue then lists. Until then its
order alone waits -- nothing more is derived for it and no end reported --
and the Connections page names it. Nor is an order's end reported while the
venue states more filled than the book holds: it is remembered, and reported
after them though the venue lists the order no more. An answer naming no
execution (the book keeps the fact unplaced) settles nothing, nor does any
failure with no code, however often it comes. However often the book refuses
a fill by its code, the end waits, and the page names the order with that
code: an end frees in the book what the venue filled, to be placed again. So
a fill the book will never record leaves its placement working there, and
named: only this plugin's report ends one, and no act of a person's does.

**The firm's controls.** It reads the trading instructions in force on start
and hears each change. Under a pause or a stop it sends nothing new: a queued
placement is held, and sent once the instruction is lifted if the book still
holds it queued. A stop is a standing state: while one is in force, each
order known to work under it has a cancel the venue took, or one is asked for
again at each poll, reported as a fact naming the stop's entry, and the page
names it until then. No replace is sent and no quote accepted meanwhile. An
order whose account is not known, nor can be read, is under any stop.

**A change the `ems` asks for**, read from the placement's change requests: a
cancel sent at the venue; a replace sent where the venue changes the order
(`Venue.replace`), reported replaced with the quantity and limit now, a new
order the venue answers followed from there with the old one's fills carried.
What is sent and what is reported are two quantities: the venue is asked in
its present order's own (`Change.quantity`), read just before, and the book
told the placement's total. Where the adapter has not declared what its venue
counts (`Venue`), or the figure could order more than was asked for, nothing
is sent and the change is rejected `unsupported`; the Trader never cancels an
order to place it anew, which is the `ems`'s. A replace the venue already
shows whole, as one taken before a restart, is told and not sent. One is sent
at a time: the next waits, named, until the venue has answered the last and
the book been told, and, as the book closes every replace open with the first
one's report, is then named as never sent.
A change the venue refused, or one not offered, is the placement rejected
while it works: the request ends refused and the placement works on. The event
names no change, so the book takes it for the change last asked for, or for
the placement's own rejection where it holds none open: an order the venue
rejects with a change open is taken for a change refused, and a change
refused that the book no longer holds open ends the placement there. A
replace never answered is not sent again. An adapter streaming updates names
a refused change by the events `order_replace_rejected` and
`order_cancel_rejected`.

**Its catalogue**, per venue account code, published on start and when
trading is enabled (ReportVenueCatalogue), none for a read-only account; no
execution acknowledgement; never a strategy. From 0.31.0 (contract v26) it
carries the environment the session reached, where the adapter states one
(`Venue.environment`, read from the vendor's host with
`meridian.reached_environment`): the second key of the agents' demo-only
guard, which counts a connection with no report live.

**Venue-originated fills** (contract v23): an order the venue lists on a
mapped account that no placement names is never recorded as an order: only
its fills after the plugin first watched the account are reported, on no
placement (`Watched` keeps when, and each such order's fills), so the book
holds them unmatched until the `ems` accepts or answers DK. Once accepted,
the accept's placement is adopted and the order's later fills reported on it.

**Charges and a stated settlement date** (0.31.0; ruling 213: SnapTrade's
trading.py onto the SDK). An adapter whose venue states charges apart from
its orders -- an account's activities -- answers `charges(code)`, each a
`VenueCharge` naming the venue order it is on: a fee on a placement that
ended with nothing filled is reported as its charge (kind cancel where the
placement was cancelled, else exchange), and a commission on a trade on its
placement, or for a venue-originated order on no placement, kept unplaced
and reported again on the placement an accept creates. Each order is looked
for over `CHARGE_POLLS` polls after it ended or last filled on no placement,
and each charge is reported once (`charged`, noted in storage). An adapter
whose venue states a fill's settlement date (`stated_settlement(code,
order, traded)`) has it sent where the date read answers none, rather than
the fill waiting.

What the venue is and how it is reached -- its API, FIX, a stream -- is the
adapter's, never here.
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import json
import logging
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Iterable,
    Iterator,
    Mapping,
    Sequence,
)
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, tzinfo
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol, cast

from ..._durable import write_whole
from ..._execution_id import fact_key
from ..._numbers import number
from ...client import READ_DEADLINE, AccountScope, act_key
from ...errors import CallFailed, CommandRefused, MeridianError
from ...operations import (
    DateBasis,
    DateRuleRef,
    Fee,
    Finality,
    Money,
    PlacementChange,
    VenueCatalogue,
    VenueOrderType,
    as_decimal,
)
from ...plugin.v1 import operations_pb2 as ops
from ...v1 import sidecar_pb2
from .._generated.connectivity import Role
from .._tickers import TickerVenues, _hooks, _noting, _symbol, _symbol_filled, _symbol_noted
from ._bookkeeping import (
    Sent,
    VenueRefused,
    VenueUnanswered,
    _said_unknown,
    bust_id,
    fill_id,
    filled_in_book,
    first_source,
    place_once,
    raw_or_unkept,
    report_status_not_mapped,
    resolve_unanswered,
    venues_executions,
)
from ._price import LEAST_PLACES, average_of, inferred, places_of
from ._telling import Fact, Telling, said

log = logging.getLogger("meridian.roles.connectivity")


#: The states of a placement whose order may work at the venue still: one done
#: for the day fills again on another. Suspended is a condition of these.
_OPEN = (
    ops.PLACEMENT_STATE_SENT,
    ops.PLACEMENT_STATE_WORKING,
    ops.PLACEMENT_STATE_DONE_FOR_DAY,
)
#: The states a placement does not leave.
_OVER = (
    ops.PLACEMENT_STATE_FILLED,
    ops.PLACEMENT_STATE_CANCELLED,
    ops.PLACEMENT_STATE_EXPIRED,
    ops.PLACEMENT_STATE_REJECTED,
)


def _unknown_in_book(placement: ops.Placement) -> bool:
    """Whether the book holds the placement said outcome unknown."""
    return any(
        held.condition == ops.PLACEMENT_CONDITION_OUTCOME_UNKNOWN
        for held in placement.status.conditions
    )


def _status_in_book(placement: ops.Placement) -> str:
    """The venue status the book holds the placement said outcome unknown
    for, `venue status not mapped`; "" for none."""
    return next(
        (
            held.status_as_reported.code
            for held in placement.status.conditions
            if held.condition == ops.PLACEMENT_CONDITION_OUTCOME_UNKNOWN
            and held.unknown_reason == ops.UNKNOWN_REASON_VENUE_STATUS_NOT_MAPPED
        ),
        "",
    )


#: The places a fill's price worked out from two averages is rounded to
#: where the division is not exact.
PRICE_PLACES = 8
#: How many polls that read a placement's order after it filled look for a
#: bust; then it is let go.
ENDED_POLLS = 10
#: How many polls answered with an order shown working, after the venue took
#: its cancel, before the page names it: one not answered shows nothing.
CANCEL_POLLS = 3
#: The seconds the book is given to answer each call an order's fills make,
#: every time it is asked again within it: longer than the sidecar waits for
#: the book, and far under what a refusal for load is otherwise waited out
#: (`client.LOAD_WAIT_MOST_SECONDS`), since the Trader's other orders wait
#: meanwhile. Once one is given no answer, each after it in that poll is
#: given the shorter time; a refusal that came back shortens none.
_BOOK_SECONDS = 10.0
_HURRIED_SECONDS = 2.0
#: How many failures the Connections page names; more are counted.
NAMED_MOST = 3
#: How many polls after an order ended, or last filled on no placement, its
#: charges are looked for.
CHARGE_POLLS = 10
HOLDING = (ops.TRADING_INSTRUCTION_VALUE_PAUSE, ops.TRADING_INSTRUCTION_VALUE_STOP)

Json = dict[str, Any]
#: What the venue offers: each order type with its times in force.
Catalogue = tuple[tuple[int, tuple[int, ...]], ...]

#: The categories a venue's statuses are mapped to (venue.py's STATUSES).
WORKING, FILLED, CANCELLED, REJECTED = "working", "filled", "cancelled", "rejected"
EXPIRED, SUSPENDED, DONE_FOR_DAY, REPLACED = "expired", "suspended", "done for day", "replaced"
ENDING = {CANCELLED: "cancelled", REJECTED: "rejected", EXPIRED: "expired", FILLED: "filled"}


class Stated(datetime):
    """A time as the venue stated it, past the microsecond a `datetime`
    holds: `nanos`, the nanoseconds beyond it (0 to 999), which the
    derivation's trade time keeps (M8 section 9 item 3, field 5)."""

    nanos: int = 0


def _ns(moment: datetime) -> int:
    return (
        int(moment.timestamp()) * 1_000_000_000
        + moment.microsecond * 1000
        + getattr(moment, "nanos", 0)
    )


def _ns_or_0(moment: datetime | None) -> int:
    """A time the venue states, in nanoseconds; 0 where it states none."""
    return 0 if moment is None else _ns(moment)


#: A source of an execution ID, in the words a notice says it in.
_SOURCE_WORDS: dict[int, str] = {
    ops.EXECUTION_ID_SOURCE_VENUE: "venue",
    ops.EXECUTION_ID_SOURCE_DERIVED: "derivation",
}


def _recorded(done: Any) -> str:
    """The book's ID of the execution a report recorded; "" for none."""
    return str(done.execution.execution_id) if done.HasField("execution") else ""


def moment(value: Any) -> datetime | None:
    """A time the venue states, in ISO 8601, to the nanosecond: a `Stated`
    where it states places past the microsecond, which a `datetime` cannot
    hold; UTC where it states no zone. None where it is not a time."""
    if not isinstance(value, str) or not value:
        return None
    text = value.replace("Z", "+00:00")
    # Python takes at most six places of a second; the next three are kept.
    head, dot, rest = text.partition(".")
    nanos = 0
    if dot:
        digits = "".join(c for c in rest if c.isdigit())
        zone = rest[len(digits) :]
        text = f"{head}.{digits[:6]}{zone}"
        nanos = int(digits[6:9].ljust(3, "0"))
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    if not nanos:
        return parsed
    stated = Stated(
        parsed.year,
        parsed.month,
        parsed.day,
        parsed.hour,
        parsed.minute,
        parsed.second,
        parsed.microsecond,
        parsed.tzinfo,
        fold=parsed.fold,
    )
    stated.nanos = nanos
    return stated


# ── What the adapter speaks in ──────────────────────────────────────────


@dataclass(frozen=True)
class Asked:
    """A placement as the venue is asked to place it; from 0.32.0 a
    good-till-date order's expiry, its order's `expire_date` (ISO 8601, in
    the venue's day) and `expire_time_ns` for good-till-time, empty and 0
    for any other."""

    placement_id: str
    symbol: str
    side: int
    order_type: int
    time_in_force: int
    quantity: Decimal
    limit: Decimal | None = None
    stop: Decimal | None = None
    expire_date: str = ""
    expire_time_ns: int = 0


@dataclass(frozen=True)
class Change:
    """A replace as the venue is asked to make it: the quantity, limit and
    time in force now, and the order's type, side and stop as they stand."""

    #: The whole quantity of the venue's present order, its own fills in it
    #: and those of the orders it replaced not: never the placement's total.
    #: A venue that takes what it `leaves` is sent it less the order's fills.
    #: None only where the venue's listing states no quantity and none is
    #: to be sent (`Venue.replace_quantity`, `Venue.quantity_left_out`).
    quantity: Decimal | None
    limit: Decimal | None
    time_in_force: int
    order_type: int
    side: int
    stop: Decimal | None = None
    quantity_changed: bool = False


@dataclass(frozen=True)
class VenueOrder:
    """One of the venue's orders, as the adapter read it."""

    order_id: str
    client_order_id: str
    status: str
    symbol: str = ""
    #: The order's side in the venue's words (contract v23's fills on no
    #: placement name it).
    side: str = ""
    #: This order's own, as `filled` is: of one that replaced another, what
    #: the other filled is in neither.
    quantity: Decimal | None = None
    filled: Decimal = Decimal(0)
    average: Decimal | None = None
    limit: Decimal | None = None
    placed_at: datetime | None = None
    updated_at: datetime | None = None
    filled_at: datetime | None = None
    replaced_by: str = ""
    replaces: str = ""
    # The last fill the venue states, quantity and price, where it does.
    last_fill: tuple[Decimal, Decimal] | None = None
    reason: str = ""
    # The listing market's zone where the venue states one for the order
    # (0.31.0): its fills' trade dates fall in it, else in the Trader's.
    market_zone: tzinfo | None = None
    #: Every identifier the venue states for the order's instrument beside
    #: its symbol -- a FIGI, an ISIN -- and the currency (ISO 4217) it
    #: states its price in (0.32.0): a venue-originated order's instrument
    #: is resolved by all of them, never by the symbol alone, and its fills
    #: priced in the stated currency, else the record's.
    identifiers: tuple[ops.Identifier, ...] = ()
    currency: str = ""


@dataclass(frozen=True)
class VenueCharge:
    """A charge the venue states apart from its orders (an account's
    activity), naming the venue order it is on: a `fee` (charged on an order
    that filled nothing) or a `commission` (on a trade), its amount as the
    venue states it, the currency, its dates and the raw record it is in.
    `charge_id` is the venue's ID for the charge; a venue that states none
    gives the fill's ID with the charge's kind, so two charges on one fill
    (a commission and a fee) never share one: it is the charge's key in the
    book (PO 74)."""

    charge_id: str
    venue_order_id: str
    kind: str
    amount: Decimal
    currency: str
    trade_date: str = ""
    settlement_date: str = ""
    raw_key: str = ""


@dataclass(frozen=True)
class Fill:
    """One fill as the venue stated it on its trade updates."""

    quantity: Decimal
    price: Decimal
    at: datetime | None


@dataclass(frozen=True)
class VenueQuote:
    """One dealer's quote on the firm's RFQ, as the adapter read it (0.32.0;
    contract v27, W11.40): the dealer by its code at the venue, the dealer's
    own quote ID (FIX QuoteID, 117), the side it quoted in the venue's words
    (its offer to a buyer, its bid to a seller), its price and quantity,
    when it was received and until when it stands (ValidUntilTime, 62), and
    whether it is `open`, `expired` or `withdrawn`."""

    dealer: str
    dealer_quote_id: str
    side: str
    price: Decimal
    quantity: Decimal | None = None
    received_at: datetime | None = None
    valid_until: datetime | None = None
    status: str = "open"
    raw_key: str = ""


class Venue(Protocol):
    """What the Trader asks of a venue (venue.py).

    An adapter may also say which environment its session reached, as an
    attribute `environment` (contract v26): `live`, `paper` or `sandbox`,
    read from the host it called (`meridian.reached_environment`), empty for
    no report. The Trader reads it where it is, so an adapter written
    before 0.31.0 reports none.

    **What a quantity on its replace counts** is read the same way, as the
    attribute `replace_quantity`:

    - `total`: this order's own total, its fills in it and those of the
      orders it replaced not;
    - `leaves`: what is left to fill, as FIX's LeavesQty;
    - `none`: the venue takes no quantity on a replace.

    Absent, or any other word, it is not known. A venue that counts the fills
    of every order in the chain, as FIX's OrderQty does, has no word yet and
    declares none. `quantity_left_out`, True, says the adapter sends no
    quantity on a replace that changes none (`Change.quantity_changed`), and
    that the venue then works only what the order had left.

    Where a quantity is to be sent, a replace is rejected `unsupported`, and
    nothing sent, if the order has filled and the meaning is `leaves` or not
    known (or not known, and an order before it filled), if the figure is no
    more than the order has filled, or if the venue's orders do not come to
    the total the book holds."""

    #: The venue's statuses by their category; any other is not mapped.
    #: From 0.32.0 (contract v27) an adapter may answer
    #: `placement_types(code)`, the placement types the venue takes beside
    #: DMA (`ops.PLACEMENT_TYPE_*`); and, where it takes RFQs,
    #: `request_quotes(code, asked)` (the request's ID and its raw record's
    #: key), `quotes(code, request_id)` (each `VenueQuote` and the raw
    #: record's key) and `accept_quote(code, request_id, quote, asked)` (the
    #: order the acceptance made, as `place` answers it, its client order ID
    #: the placement's ID, `asked.placement_id`, by which an acceptance
    #: whose answer was lost is found).
    #: An adapter may also answer `charges(code)` (a list of `VenueCharge`)
    #: and `stated_settlement(code, order, traded)` (the settlement date the
    #: venue states for an order's fill, "" for none); the Trader asks
    #: either only where the adapter has it.
    #: `replace` is given the venue's order as it was just listed.
    statuses: dict[str, str]
    #: The sides it places, by the contract's, in its words.
    sides: dict[int, str]
    #: The contract's side for each of the venue's words for one.
    sides_said: dict[str, int]
    source: str

    def accounts(self) -> tuple[str, ...]: ...

    def catalogue(self, code: str) -> Catalogue: ...

    def place(self, code: str, asked: Asked) -> tuple[VenueOrder, str]: ...

    def orders(self, code: str) -> tuple[list[VenueOrder], str]: ...

    def cancel(self, code: str, order_id: str) -> str: ...

    def replace(
        self, code: str, order: VenueOrder | None, order_id: str, change: Change
    ) -> tuple[VenueOrder | None, str]: ...

    def not_replaceable(self, change: Change) -> str: ...

    def keep(self, name: str, record: Json) -> str: ...


# ── What it keeps in storage ────────────────────────────────────────────


@dataclass(frozen=True)
class _Replacing:
    """A replace the venue has not answered: the request, the placement's
    total and limit it asked for, the quantity the venue was asked, and the
    order as listed just before."""

    request: str
    total: Decimal
    limit: ops.Money | None
    sent: Decimal | None
    listed: VenueOrder

    def shown_by(self, record: VenueOrder) -> bool:
        """Whether the order shows it taken: at each figure sent, one of them
        not what it was. A change of its time in force alone never shows."""
        limit = None if self.limit is None else as_decimal(self.limit.amount)
        before, now = self.listed, (record.quantity, record.limit)
        as_sent = self.sent in (None, record.quantity) and limit in (None, record.limit)
        return as_sent and now != (before.quantity, before.limit)


@dataclass
class Worked:
    """A placement the venue holds an order for, as this plugin works it."""

    placement_id: str
    order_id: str
    code: str
    instrument_id: str
    currency: str
    venue_order_id: str = ""
    symbol: str = ""
    #: The order's account: the trading instructions binding it are read by
    #: it (`in_force`).
    account_id: str = ""
    # The filled quantity reported, and the venue's average price then: of
    # the order it holds now, the fills of any it replaced counted in
    # `carried`.
    filled: Decimal = Decimal(0)
    average: Decimal | None = None
    carried: Decimal = Decimal(0)
    fills: list[tuple[str, Decimal, str]] = field(default_factory=list)
    executions: dict[str, str] = field(default_factory=dict)
    unknown: str = ""
    unanswered: bool = False
    #: Queued in the book and noted as sent before (another pod's, or an
    #: earlier process's), with nothing reported of it: said outcome
    #: unknown once, should the venue's orders not hold it (0.37.0).
    unreported: bool = False
    #: Said outcome unknown, by this pod or one before it (the book's
    #: condition): said resolved once its order is found (0.37.0).
    said_unknown: bool = False
    acknowledged: bool = False
    ended: str = ""
    #: The venue took a cancel of the order it holds now; and how many polls
    #: have found the order working since.
    cancel_sent: bool = False
    cancel_polls: int = 0
    #: The `ems` asked for a cancel the venue has not refused.
    cancel_asked: bool = False
    #: A stop's cancel the venue took and has not refused since, as told the
    #: book: while it stands, a refusal of it ends its request there.
    stopped: Fact | None = None
    #: The order a cancel is at the venue for, not answered; and whether the
    #: venue's stream refused it before its reply came.
    cancelling: str = ""
    refused_first: bool = False
    #: How many changes the book holds refused: a stop's next cancel after one
    #: is another request, under a key of its own.
    refusals: int = 0
    #: The standing status last said, suspended or done for the day.
    standing: str = ""
    #: The changes acted on, or closed in the book before this process.
    changes: set[str] = field(default_factory=set)
    #: The placement's total quantity as the book was last told it, 0 for an
    #: accept's before a replace is asked for; and the replace not answered.
    quantity: Decimal = Decimal(0)
    replacing: _Replacing | None = None
    #: Whether the order was ever replaced, by this process or one before it:
    #: a listing may be behind that, so one that shows a change asked for now
    #: proves nothing.
    replaced: bool = False
    #: The limit as the book had it when the placement was worked again, or
    #: was last told it; and whether the venue's order is to be held to the
    #: book's figures still: a process before this one may have changed it.
    limit: Decimal | None = None
    unlike: bool = False
    #: The order's quantity before and after the last replace made in place,
    #: until the venue lists the order as it is since.
    unlisted: tuple[Decimal | None, Decimal | None] | None = None
    #: Whether a replace heard waits to be sent, and is named so.
    waits: bool = False
    #: The replaces never sent that the book closed, or that a later one went
    #: in the place of, whose terms no replace sent since names.
    unsent: dict[str, ops.ChangeRequest] = field(default_factory=dict)
    #: Those the book holds open for good, a later change refused; and the
    #: requests open when this process took the placement up, which one before
    #: it may have sent.
    late: set[str] = field(default_factory=set)
    found: set[str] = field(default_factory=set)
    symbols: set[str] = field(default_factory=set)
    ended_polls: int = 0
    waiting: bool = False
    # The latest moment the venue stated the order changed, as last read:
    # an update heard after a later read is older news, and passed over.
    seen: datetime | None = None
    # A venue-originated order's placement, created at filled by its ems's
    # accept (contract v23): only its later fills and busts are reported.
    adopted: bool = False
    # How many polls its charges have been looked for, since it ended.
    charge_polls: int = 0
    # An RFQ placement (contract v27): the venue's request, each dealer's
    # quote recorded, by its quote ID, its outcome as last recorded, and the
    # quote the `ems` picked, once accepted.
    rfq_request: str = ""
    quotes: dict[str, str] = field(default_factory=dict)
    outcomes: dict[str, int] = field(default_factory=dict)
    accepted: str = ""
    #: The quotes open when one was picked, each recorded not picked once
    #: the acceptance's order is known.
    others: tuple[str, ...] = ()
    #: The picked quote's acceptance and the others not picked are among what
    #: the book is told of the placement.
    quotes_said: bool = False
    #: Each quote's report not answered, by its key: sent again as it was.
    quotes_asked: dict[str, dict[str, Any]] = field(default_factory=dict)
    asked: Asked | None = None
    #: An accept refused for want of the symbol its request was sent under,
    #: logged once.
    no_symbol: bool = False
    #: Where its first fill's ID came from (`ops.EXECUTION_ID_SOURCE_*`), 0
    #: before one: every later fact states it, the book keeping one per
    #: placement; and whether a fill derived under another was said, once.
    source: int = 0
    source_said: bool = False
    #: How many executions the book holds on the placement from this
    #: sender, as last read (a fill's place is one more), and what the
    #: venue states filled that the book never held: an adopted order's
    #: history before it was watched, on the venue order `base_order`.
    held: int = 0
    base: Decimal = Decimal(0)
    base_order: str = ""
    #: Each fill or bust sent and not answered, by its ID: sent again as the
    #: same request, so the book's key check finds the one it may hold.
    #: While it holds one, nothing more is derived for the order.
    pending: dict[str, Kept] = field(default_factory=dict)
    #: The venue's record of the order ended, and its raw record's key, until
    #: that end is reported: read again where the venue lists it no more.
    ending: tuple[VenueOrder, str] | None = None
    #: Each fill standing on the placement, as the book holds it: what
    #: `filled`, `carried`, `average` and `fills` are counted from.
    _stands: list[_Stand] = field(default_factory=list)
    #: What the venue was paid for `base`; None where it is not known.
    _base_paid: Decimal | None = None
    #: The venue orders replaced, each as last listed: read on, since one may
    #: have filled, or have a fill taken back, after it was last read.
    _before: dict[str, tuple[VenueOrder, str] | None] = field(default_factory=dict)
    #: A fact the book holds under another request, and no read has shown.
    _unshown: str = ""
    #: The venue's own average of each of its orders, and what it had filled
    #: then, as last read with the book holding that.
    _averages: dict[str, tuple[Decimal, Decimal]] = field(default_factory=dict)


@dataclass(frozen=True)
class _Stand:
    """A fill standing on a placement: its venue execution ID, the book's,
    the venue order it is of, its quantity, its price (None where the book
    names none) and its trade date."""

    fact: str
    execution_id: str
    order: str
    quantity: Decimal
    price: Decimal | None
    traded: str


def _paid(fills: Iterable[tuple[Decimal, Decimal | None]]) -> Decimal | None:
    """What fills were paid in all; None where one's price is not known."""
    paid = Decimal(0)
    for quantity, price in fills:
        if price is None:
            return None
        paid += quantity * price
    return paid


def _price_of(execution: ops.Execution) -> Decimal | None:
    return as_decimal(execution.price.amount) if execution.HasField("price") else None


@dataclass
class Kept:
    """A fill or bust sent and not answered: its request, sent again as it
    was, so the book's key check answers it; what the order stands filled at
    once the book holds it, and a fill's average then; and, for a bust, the
    fill it takes back."""

    asked: dict[str, Any]
    filled: Decimal
    average: Decimal | None = None
    busts: tuple[str, Decimal, str] | None = None


@dataclass
class Originated:
    """A venue order no placement names, on a mapped account (contract v23):
    its fills reported on no placement, until an accept's placement names it.
    `filled` counts from what it had filled before the plugin watched the
    account, which is never reported."""

    venue_order_id: str
    code: str
    client_order_id: str = ""
    symbol: str = ""
    side: int = 0
    instrument_id: str = ""
    currency: str = ""
    filled: Decimal = Decimal(0)
    average: Decimal | None = None
    fills: list[tuple[str, Decimal, str]] = field(default_factory=list)
    executions: dict[str, str] = field(default_factory=dict)
    #: What each fill was reported for, its quantity and price, by its ID: a
    #: plugin of this role alone is not listed a fill on no placement.
    terms: dict[str, tuple[Decimal, Decimal]] = field(default_factory=dict)
    adopted: str = ""
    missing: bool = False
    # Its charges on no placement, by charge ID, reported again on an
    # accept's placement; and how many polls they have been looked for.
    charges: dict[str, Json] = field(default_factory=dict)
    charge_polls: int = 0
    #: A fill sent and not answered -- its ID, the filled quantity it brings
    #: the order to and its trade date -- kept before it is sent: the book
    #: is read for it before another is derived.
    sent: tuple[str, Decimal, str] | None = None
    #: What the venue states filled that an accept's placement never held:
    #: the order's history and its fills left on no placement, kept at the
    #: first adoption, so a restart counts on from the same.
    base: Decimal | None = None
    #: The venue last listed it as ended: it may list it no more, and a stop
    #: has nothing to cancel.
    over: bool = False
    #: What the book was told it paid, from the average it was counted on
    #: from; None once a bust or a fill found in the book left that unknown.
    _paid: Decimal | None = None

    def held(self) -> Json:
        return {
            "venue_order_id": self.venue_order_id,
            "code": self.code,
            "client_order_id": self.client_order_id,
            "symbol": self.symbol,
            "side": self.side,
            "instrument_id": self.instrument_id,
            "currency": self.currency,
            "filled": str(self.filled),
            # To the places a number is read back with.
            "average": None if self.average is None else str(round(self.average, 12)),
            "fills": [[f, str(c), d] for f, c, d in self.fills],
            "executions": self.executions,
            "terms": {f: [str(q), str(p)] for f, (q, p) in self.terms.items()},
            "adopted": self.adopted,
            "charges": self.charges,
            "sent": None
            if self.sent is None
            else [self.sent[0], str(self.sent[1]), self.sent[2]],
            "base": None if self.base is None else str(self.base),
            **({"over": True} if self.over else {}),
        }

    @staticmethod
    def of(held: Json) -> Originated:
        average = number(held.get("average"))
        return Originated(
            venue_order_id=str(held.get("venue_order_id") or ""),
            code=str(held.get("code") or ""),
            client_order_id=str(held.get("client_order_id") or ""),
            symbol=str(held.get("symbol") or ""),
            side=int(held.get("side") or 0),
            instrument_id=str(held.get("instrument_id") or ""),
            currency=str(held.get("currency") or ""),
            filled=number(held.get("filled")) or Decimal(0),
            average=average,
            fills=[
                (str(f), number(c) or Decimal(0), str(d)) for f, c, d in held.get("fills") or []
            ],
            executions={str(k): str(v) for k, v in (held.get("executions") or {}).items()},
            terms={
                str(f): (number(q) or Decimal(0), number(p) or Decimal(0))
                for f, (q, p) in (held.get("terms") or {}).items()
            },
            adopted=str(held.get("adopted") or ""),
            charges={str(k): dict(v) for k, v in (held.get("charges") or {}).items()},
            sent=_sent_of(held.get("sent")),
            base=number(held.get("base")),
            over=held.get("over") is True,
        )


def _sent_of(held: Any) -> tuple[str, Decimal, str] | None:
    if not isinstance(held, list) or len(held) != 3:
        return None
    return str(held[0]), number(held[1]) or Decimal(0), str(held[2])


def _conflict(failed: MeridianError) -> bool:
    """Whether the book holds the fact's key under another request: the
    fact it may have recorded from a reply lost, read from the book before
    the next is derived, never raised."""
    return (
        isinstance(failed, CommandRefused)
        and failed.reason == sidecar_pb2.REFUSAL_REASON_IDEMPOTENCY_CONFLICT
    )


#: The refusals that settle a fill's or bust's request: the book holds its key
#: under another request, or keeps another source of IDs for the placement, so
#: this one will never be recorded. Any other failure -- one with no code, one
#: a grant, a record or time may clear, one this SDK does not name -- does not
#: say so, and an earlier send may be recorded: the request is kept.
_SETTLING = frozenset(
    {
        sidecar_pb2.REFUSAL_REASON_IDEMPOTENCY_CONFLICT,
        sidecar_pb2.REFUSAL_REASON_EXECUTION_ID_SOURCE_CHANGED,
    }
)


#: Why nothing more is derived for an order after a key refused.
_UNSHOWN = "the book holds a fill under another request, and no read shows it yet"


class Watched:
    """When the plugin first watched each mapped account, and the venue
    orders it has reported fills of on no placement (contract v23), kept in
    a JSON file in the plugin's storage (`trading/originated.json`), written
    whole on every change, so a restart neither reports a fill twice nor
    takes an account's history for new fills."""

    def __init__(self, file: Path | None) -> None:
        self._file = file
        self.since: dict[str, datetime] = {}
        self.orders: dict[str, Originated] = {}
        if file is not None and file.exists():
            with contextlib.suppress(OSError, ValueError, TypeError, AttributeError):
                held = json.loads(file.read_text())
                for code, at in (held.get("since") or {}).items():
                    when = moment(at)
                    if when is not None:
                        self.since[str(code)] = when
                for each in held.get("orders") or []:
                    order = Originated.of(each)
                    if order.venue_order_id:
                        self.orders[order.venue_order_id] = order

    def first(self, code: str, now: datetime) -> datetime:
        """When the plugin first watched `code`: now, the first time."""
        if code not in self.since:
            self.since[code] = now
            self.save()
        return self.since[code]

    def save(self) -> None:
        if self._file is None:
            return
        write_whole(
            self._file,
            json.dumps(
                {
                    "since": {c: at.isoformat() for c, at in sorted(self.since.items())},
                    "orders": [o.held() for o in self.orders.values()],
                },
                sort_keys=True,
            ),
        )


@dataclass
class Shown:
    """What the Connections page shows of trading: counts and states only."""

    working: int = 0
    held: int = 0
    unknown: int = 0
    last_poll: datetime | None = None
    error: str = ""


class _Saying:
    """What `place_once` and a status not mapped report through: the
    Trader's own events, told until the book answers them, and an unknown
    outcome noted said only then (`keeps`)."""

    keeps = True

    def __init__(self, trader: Trader) -> None:
        self.plugin = trader.plugin
        self.report_placement = trader._say


class Trader(Role):
    """The connectivity role's work, against one venue: the connectivity
    role's class (SDK 0.35), registered with `meridian.run(roles=[...])` or
    bound to the suites' `Recorder`, or subclassed by a plugin adding its
    own events. It reads the book itself on start, so it is not seeded.

    The placements sent, the accounts trading is enabled on and the venue's
    originated orders not given (`sent`, `enabled`, `watched`) are read
    from its storage on start, after the plugin registered
    (`trading_files(edge.storage_dir())`): on a shard of its instance, or
    with a standby, the shard's own folder, which is known only then (step
    3d, item 30). With no storage granted, they are held in memory; on an
    instance run as shards or with a standby no placement is sent then, as
    a pod taking the shard over could send it again: each is held, and the
    Connections page says why."""

    #: The book is read on start (`start`), so nothing is seeded.
    seed = False
    #: From 0.39.0 a placement is sent under the `symbol` its record holds
    #: under the venue's source, valid at the send. Where it holds none, its
    #: `ticker` under the first of `ticker_venues` (venue master IDs or MICs)
    #: it holds one under, for an asset class named, is looked up at the
    #: broker (`listed_symbols(ticker, venue)`, `ListedSymbol` rows), the one
    #: equal row's symbol resolved onto the record, and the record read again
    #: (`_tickers`). `symbol_of_ticker` is accepted and never called. A
    #: subclass may name each here, the hook as a method; a keyword overrides.
    ticker_venues: Iterable[str] = ()
    symbol_of_ticker: Callable[[str, str], str] | None = None
    listed_symbols: Callable[[str, str], Any] | None = None
    ticker_asset_classes: Iterable[int] = (ops.ASSET_CLASS_EQUITY,)

    def __init__(
        self,
        venue: Callable[[], Venue | None],
        *,
        now: Callable[[], datetime],
        sent: Sent | None = None,
        enabled: Sent | None = None,
        scope: Callable[[], AccountScope] = AccountScope,
        watched: Watched | None = None,
        market_zone: tzinfo,
        price_places: int = PRICE_PLACES,
        default_currency: str = "USD",
        charged: Sent | None = None,
        latency: Any = None,
        session: str = "orders",
        poll_seconds: Callable[[], float] | float = 5.0,
        ticker_venues: Iterable[str] | None = None,
        symbol_of_ticker: Callable[[str, str], str] | None = None,
        listed_symbols: Callable[[str, str], Any] | None = None,
        ticker_asset_classes: Iterable[int] | None = None,
    ) -> None:
        self._tickers = TickerVenues.of(self, ticker_venues, ticker_asset_classes)
        self.ticker_venues = self._tickers
        #: The symbols noted beside sends, by placement, as last read.
        self._noted: dict[str, str] | None = None
        _hooks(self, symbol_of_ticker, listed_symbols)
        #: How long between its reads of the venue's orders (0.35: given
        #: here, where `run` took it before).
        self.poll_seconds = poll_seconds
        #: From 0.32.0 (contract v27): the plugin's `roles.Latency`, where it
        #: keeps one, and the name of the session its venue calls make --
        #: each call's duration its round trip, a placement sent to the
        #: venue's answer its order acknowledgement, a fill's venue time to
        #: its reading its fill delay.
        self.latency = latency
        self.session = session
        #: The charges reported, each once, by charge and placement.
        self.charged = charged if charged is not None else Sent(None)
        #: The accounts first watched in the poll under way: what their
        #: orders had filled then is their history (0.31.0).
        self._first_read: set[str] = set()
        #: The listing market's zone, the day a fill's trade date is in.
        self.market_zone = market_zone
        #: The places a fill's price worked out from two averages is rounded
        #: to where the division is not exact.
        self.price_places = price_places
        #: The currency of a fill whose instrument's record names none.
        self.default_currency = default_currency
        self._venue = venue
        self._now = now
        self._scope = scope
        #: Which of its trading files it was not given: read from storage on
        #: start, once the plugin registered (`_from_storage`).
        self._not_given = (sent is None, enabled is None, watched is None, charged is None)
        self._sent = sent if sent is not None else Sent(None)
        self.enabled = enabled if enabled is not None else Sent(None)
        self.instructions: dict[tuple[Any, ...], ops.TradingInstruction] = {}
        #: Each target's last instruction's place in the journal, one lifted
        #: too: a read older than what was heard changes nothing.
        self._instructed: dict[tuple[Any, ...], ops.JournalRef] = {}
        #: The instructions are to be read again: the stream opened, and one
        #: set before it did was not heard.
        self._reread = False
        #: Whether a start reads the book now; and that a stop's cancels have
        #: not been looked at since one did.
        self._starting = self._unstopped = False
        #: Placements, and accepts by their fills, heard and not taken up. A
        #: process that stops first loses them: the next finds each in the
        #: book it reads on start.
        self._heard: dict[str, ops.Placement] = {}
        self._awake = asyncio.Event()
        self._running = False
        self.working: dict[str, Worked] = {}
        self.held: dict[str, ops.Placement] = {}
        self.decided: set[str] = set()
        self.venue_orders: set[str] = set()
        #: Venue-originated orders (contract v23): when each mapped account
        #: was first watched, and each order's fills on no placement.
        self.watched = watched if watched is not None else Watched(None)
        #: The venue orders filled before the plugin watched their account,
        #: said once in the log.
        self.history: set[str] = set()
        #: The places the venue's averages are rounded to, the most seen.
        self._averages_to = LEAST_PLACES
        #: Each fact on no placement sent and not answered, by its ID: sent
        #: again as the same request.
        self._unplaced_asked: dict[str, Kept] = {}
        #: Why the book does not hold all the venue states filled, by the
        #: placement, or the venue order on none: the page's error names it.
        self._unbooked: dict[str, str] = {}
        #: Each execution the book answered a report with, by placement and
        #: ID, counted until a read of the book has reached it.
        self._answered: dict[str, dict[str, ops.Execution]] = {}
        #: The seconds the next call an order's fills make is given.
        self._patience = _BOOK_SECONDS
        #: Whatever else was not sent, not read or given up, in words, by its
        #: kind and name, until it is settled; and why this poll was cut short.
        self._unseen: dict[tuple[str, str], str] = {}
        self._unread = ""
        #: What the book is told of each placement -- the venue's events, a
        #: stop's cancels -- in one ordered list each.
        self._telling = Telling(self._act)
        #: Each accept's placement not taken up yet: its order's fills on no
        #: placement not all answered, or the book not read.
        self._accepted: dict[str, ops.Placement] = {}
        #: Each venue order on no placement whose fills are not all in the
        #: book, as last listed.
        self._owed: dict[str, tuple[str, VenueOrder, str]] = {}
        #: The facts on no placement the book holds under another request.
        self._conflicted: set[str] = set()
        self.watermark: ops.Watermark | None = None
        self.published: dict[str, tuple[Catalogue, str, tuple[int, ...]]] = {}
        #: The accounts the key reached when last asked, by their codes.
        self.reached: tuple[str, ...] = ()
        #: Each RFQ dealer's venue master ID by its code at the venue, ""
        #: where the deployment holds none (contract v27).
        self._dealers: dict[str, str] = {}
        self.shown = Shown()
        #: Why nothing is sent, said on the Connections page: no storage is
        #: granted to an instance run as shards or with a standby, so at most
        #: once cannot hold (`_from_storage`); "" where it holds.
        self._unsafe = ""
        self._lock = asyncio.Lock()
        #: Set once it has read the book on start: a placement heard before
        #: then is the start's to find.
        self.started = asyncio.Event()

    @property
    def me(self) -> str:
        """This plugin's instance: the placements naming it are its own."""
        return str(self.plugin.identity.instance_id)

    def _trade_date(self, at: datetime, zone: tzinfo | None = None) -> date:
        """The date a fill's time falls on in the listing market's zone: the
        order's, where the venue states one, else the Trader's."""
        return at.astimezone(zone or self.market_zone).date()

    async def _call(self, work: Callable[..., Any], *args: Any) -> Any:
        """A venue's call: awaited where the adapter's client is async (from
        0.31.0), else off the loop, since its client blocks."""
        started = self._clock_ns()
        try:
            if inspect.iscoroutinefunction(work):
                return await work(*args)
            return await asyncio.to_thread(work, *args)
        finally:
            if self.latency is not None:
                self.latency.rtt(self.session, self._clock_ns() - started)
                self.latency.alive(self.session)

    async def _ask_once(self, pid: str, work: Callable[..., Any], *args: Any) -> Any:
        """A venue's call that sends, replaces or accepts for a placement.
        Whatever an adapter raises beside its refusals, the venue may have
        taken it: its outcome is not known, as where it did not answer, and
        the failure named until the venue shows what became of it."""
        try:
            return await self._call(work, *args)
        except (VenueRefused, VenueUnanswered):
            raise
        except Exception as failed:
            what = getattr(work, "__name__", "act")
            self._name("asked", pid, f"the venue's {what} failed: {said(failed)}")
            raise VenueUnanswered(said(failed), "") from failed

    def _clock_ns(self) -> int:
        return _ns(self._now())

    def _raw(self, key: str) -> ops.RawRecordRef:
        reference: ops.RawRecordRef = raw_or_unkept(self.plugin, key)
        return reference

    def mapped(self) -> frozenset[str]:
        """The venue account codes its `ems` mapped on this instance, as the
        account scope last delivered its map (W11.22)."""
        held = self._scope().venue_account_map
        if held is None:
            return frozenset()
        return frozenset(
            mapping.venue_account_code
            for mapping in held.mappings
            if mapping.connectivity_instance_id == self.me and mapping.venue_account_code
        )

    def trading_on(self, code: str) -> bool:
        """Whether trading is enabled on an account: read-only until the
        connectivity role's admin enables it."""
        return code in self.enabled

    def catalogue_of(self, venue: Venue, code: str) -> Catalogue:
        return venue.catalogue(code) if self.trading_on(code) else ()

    def offered(self, code: str) -> Catalogue:
        """What the venue offers on an account now: none on a read-only one."""
        venue = self._venue()
        return self.catalogue_of(venue, code) if venue is not None else ()

    # ── Reading the book ────────────────────────────────────────────────

    async def start(self) -> None:
        """On start: the instructions in force, its placements' orders, to
        work again what it was working; then its catalogue. Nothing is sent:
        no change is heard yet, so what is queued or asked for is left to the
        first poll, which reads it again, and so are a stop's cancels."""
        self._starting = True
        try:
            await self._read_instructions()
            await self.catch_up(since=None)
        finally:
            self._starting = False
        self._reread = self._unstopped = True
        await self._telling.tell_new()
        self._show_error()
        await self.publish(fresh=True)

    async def catch_up(self, since: ops.Watermark | None) -> None:
        """The book's placements changed since `since`, each worked on; on
        start, all. After it, one that fails holds back no other: the next
        read asks for the same again."""
        cursor, failed = "", False
        reached: dict[str, ops.PartitionSequence] | None = None

        async def resumed(placement: ops.Placement, order: ops.Order | None) -> None:
            nonlocal failed
            try:
                await self._resume(placement, order)
                self._settled("placement", placement.placement_id)
            except MeridianError as why:
                if since is None:
                    raise
                failed = True
                self._name("placement", placement.placement_id, f"not taken up: {said(why)}")
                log.warning("%s: read again at the next poll: %s", placement.placement_id, why)

        while True:
            listed = await self.list_orders(since=since, cursor=cursor)
            orders = {order.order_id: order for order in listed.orders}
            for order in listed.orders:
                for placement in order.placements:
                    await resumed(placement, order)
            for placement in listed.placements:
                await resumed(placement, orders.get(placement.order_id))
            # Each page is stamped at its own read, and a change made between
            # two may be on neither: the next read is from the lowest mark a
            # partition had, or from its start where a page named none.
            at = {p.partition: p for p in listed.watermark.partitions}
            if reached is not None:
                at = {
                    p: min(held, at[p], key=lambda each: each.sequence)
                    for p, held in reached.items()
                    if p in at
                }
            reached = at
            if not listed.next_cursor:
                if listed.HasField("watermark") and not failed:
                    self.watermark = ops.Watermark(partitions=reached.values())
                return
            cursor = listed.next_cursor

    async def _resume(self, placement: ops.Placement, order: ops.Order | None) -> None:
        if placement.connectivity_instance_id != self.me:
            return
        if placement.status.state != ops.PLACEMENT_STATE_QUEUED:
            # Held back while queued; the book has moved it on since (the
            # ems cancelled it, say), so it is held no longer.
            self.held.pop(placement.placement_id, None)
            self._settled("queued", placement.placement_id)
        if placement.status.state in _OVER:
            pid = placement.placement_id
            filled = placement.status.state == ops.PLACEMENT_STATE_FILLED
            if filled or not _unknown_in_book(placement):
                # What it was refused no longer matters: the book has its end.
                self._telling.dropped.pop(pid, None)
                self._settled("unknown", pid)
            elif pid not in self._telling.dropped:
                # Its quantity stays committed there: named by a process that
                # did not see the report resolving it refused, too.
                self._name("unknown", pid, "rejected, its outcome still unknown in the book")
            self._settled("asked", pid)
        if await self._adopt(placement):
            return
        self.venue_orders.update(placement.venue_order_ids)
        if placement.venue_order_id:
            self.venue_orders.add(placement.venue_order_id)
        state = placement.status.state
        worked = self.working.get(placement.placement_id)
        if worked is None and state in _OPEN:
            worked = await self._worked(placement, order)
            if worked is None:
                return
            worked.acknowledged = bool(placement.venue_order_id)
            self._read_back(worked, await self._book_holds(worked, order))
            if worked.venue_order_id or worked.rfq_request:
                worked.said_unknown = _unknown_in_book(placement)
            else:
                # Sent, and no venue order ID in the book: looked for by its
                # client order ID, and said outcome unknown once should the
                # venue's orders not hold it (PO 72).
                self._unanswered(worked, placement)
            self.working[placement.placement_id] = worked
            self.decided.add(placement.placement_id)
            log.info("working %s again: %s filled", placement.placement_id, worked.filled)
        if (
            state == ops.PLACEMENT_STATE_QUEUED
            and placement.placement_id not in self.decided
            and placement.placement_id not in self.working
        ):
            await self.on_queued(placement, order)
            worked = self.working.get(placement.placement_id)
        if worked is not None and self._starting:
            self._heard.setdefault(placement.placement_id, placement)
            return
        if worked is not None and worked.rfq_request:
            await self._picked(placement, worked)
        if worked is not None:
            await self._asked_to_change(placement, order, worked)

    async def _adopt(self, placement: ops.Placement) -> bool:
        """A placement an accept created at filled for a venue-originated
        order (contract v23): its order's later fills are reported on it from
        here. True where the placement is one."""
        held = self.watched.orders.get(placement.venue_order_id)
        if held is None or not placement.venue_order_id:
            return False
        pid = placement.placement_id
        if held.adopted == pid and pid in self.working:
            return True
        if held.adopted and held.adopted != pid:
            # A second accept, of fills left on none by the first: the order's
            # later fills are reported on the first's placement alone.
            return True
        # Taken up once the book is read and each fill of the order sent on
        # no placement is answered: until then nothing more is derived for
        # it, and each poll tries again.
        self._accepted.setdefault(pid, placement)
        why = await self._alone(self._taken_up(placement, held))
        if not self._booked_whole(held.venue_order_id, held.code, why):
            return True
        del self._accepted[pid]
        # Its charges kept on no placement, reported again on it (0.31.0).
        for charge_id, charge in sorted(held.charges.items()):
            await self._charge(placement.placement_id, charge_id, charge)
        return True

    async def _taken_up(self, placement: ops.Placement, held: Originated) -> str:
        """An accept's placement worked from here; why not yet, else ""."""
        worked = Worked(
            placement_id=placement.placement_id,
            order_id=placement.order_id,
            code=placement.venue_account_code or held.code,
            account_id=placement.account_id,
            instrument_id=held.instrument_id,
            currency=held.currency or self.default_currency,
            venue_order_id=held.venue_order_id,
            symbol=held.symbol,
            acknowledged=True,
            adopted=True,
        )
        book = await self._book_holds(worked)
        mine = venues_executions(worked.placement_id, book)
        moved = {e.venue_execution_id for e in mine}
        # Any fill will do, one entered by hand too: a read that shows one the
        # accept moved shows them all.
        if held.sent is None and not book:
            return "the fills accepted are not in the book's read yet"
        for fact, kept in list(self._unplaced_asked.items()):
            # A bust of a fill now on the placement is derived there, under
            # the same key.
            if (
                kept.busts is not None
                and kept.asked["venue_order_id"] == held.venue_order_id
                and kept.busts[0] in moved
            ):
                del self._unplaced_asked[fact]
        if self._waits(held.venue_order_id):
            return "a fill or bust on no placement is not answered"
        if held.sent is not None and not await self._sent_in_book(held):
            return _UNSHOWN
        # What the venue states filled beyond the fills on no placement the
        # accept moved onto the placement -- those this process reported, by
        # their IDs, never the placement's later fills -- is the order's
        # history, or fills left on no placement, never reported: counted on
        # from, as the book is read before each fill. Kept at the first
        # adoption, so a restart counts on from the same (M8 section 9
        # item 3).
        if held.base is None:
            theirs = [e for e in mine if e.venue_execution_id in held.executions]
            count = filled_in_book(worked.placement_id, theirs)
            held.base = max(held.filled - count, Decimal(0))
        worked.base, worked.base_order = held.base, held.venue_order_id
        stood = {fact for fact, _, _ in held.fills}
        paid = _paid(
            (as_decimal(e.quantity), _price_of(e))
            for e in mine
            if e.venue_execution_id in stood and not e.supersedes
        )
        if held.average is not None and paid is not None:
            worked._base_paid = held.average * held.filled - paid
        self._read_back(worked, book)
        held.adopted = worked.placement_id
        self.watched.save()
        self.working[worked.placement_id] = worked
        self.decided.add(worked.placement_id)
        self.venue_orders.add(held.venue_order_id)
        log.info(
            "%s: the accept's placement %s names it; its later fills are reported there",
            held.venue_order_id,
            worked.placement_id,
        )
        return ""

    async def _book_holds(
        self, worked: Worked, order: ops.Order | None = None
    ) -> list[ops.Execution]:
        """The executions the book holds on a worked placement, read whole:
        its order's record's, which carries every one, where the read gave
        it; else its account's book read to the last page, never one page
        of it (M8 section 9 item 3)."""
        if order is not None:
            return [e for e in order.executions if e.placement_id == worked.placement_id]
        found: dict[str, ops.Execution] = {}
        reached: dict[str, int] | None = None
        async for listed in self._book(worked.account_id):
            at = {p.partition: p.sequence for p in listed.watermark.partitions}
            reached = (
                at
                if reached is None
                else {p: min(s, at[p]) for p, s in reached.items() if p in at}
            )
            for each in listed.orders:
                for execution in each.executions:
                    if execution.placement_id == worked.placement_id:
                        found[execution.execution_id] = execution
            for execution in listed.executions:
                if execution.placement_id == worked.placement_id:
                    found.setdefault(execution.execution_id, execution)
        # An answered execution counts until a read shows it, or read past
        # its place in the journal: one missing then is not in the book.
        answered = self._answered.get(worked.placement_id, {})
        for eid, held in list(answered.items()):
            last = held.last_change
            passed = last.sequence and (reached or {}).get(last.partition, 0) >= last.sequence
            if eid in found or passed:
                del answered[eid]
        return list(found.values())

    def _read_back(self, worked: Worked, executions: Sequence[ops.Execution]) -> None:
        """A worked placement's fills as the book holds them, from one whole
        read: what it holds filled from this sender (with what the venue
        states the book never held), what replaced orders carried, each
        execution by its venue ID, how many there are, each fill standing
        (a later bust takes them back) and its first source. An execution
        the book answered a report with counts while no read has reached it."""
        pid = worked.placement_id
        read = {e.execution_id for e in executions}
        behind = [e for i, e in self._answered.get(pid, {}).items() if i not in read]
        executions = [*executions, *behind]
        mine = venues_executions(pid, executions)
        worked.held = len(mine)
        worked.executions = {e.venue_execution_id: e.execution_id for e in mine}
        superseded = {e.supersedes for e in mine if e.supersedes}
        worked._stands = [
            _Stand(
                e.venue_execution_id,
                e.execution_id,
                # A fill booked before the venue order was stated on it
                # carries it in its cumulative ID's prefix.
                e.venue_order_id or e.venue_execution_id.rpartition(":")[0],
                as_decimal(e.quantity),
                _price_of(e),
                e.trade_date,
            )
            for e in mine
            if e.execution_id not in superseded and as_decimal(e.quantity) > 0
        ]
        self._count(worked)
        worked.source = first_source(pid, executions)

    @staticmethod
    def _count(worked: Worked) -> None:
        """What a placement has filled, from the fills standing on it."""
        worked.fills, cumulative = [], worked.base
        for each in worked._stands:
            cumulative += each.quantity
            worked.fills.append((each.fact, cumulative, each.traded))
        worked.filled = cumulative
        if worked.venue_order_id:
            own, paid = Trader._held_of(worked, worked.venue_order_id)
            worked.carried = worked.filled - own
            worked.average = paid / own if own and paid is not None else None

    @staticmethod
    def _held_of(worked: Worked, venue_order_id: str) -> tuple[Decimal, Decimal | None]:
        """What the book holds filled of one of a placement's venue orders,
        with what it never held of it (`base`), and what was paid for it."""
        own = [(s.quantity, s.price) for s in worked._stands if s.order == venue_order_id]
        filled, paid = sum((q for q, _ in own), Decimal(0)), _paid(own)
        if worked.base and venue_order_id == worked.base_order:
            filled += worked.base
            if paid is not None and worked._base_paid is not None:
                return filled, paid + worked._base_paid
            return filled, None
        return filled, paid

    async def _order_of(self, placement: ops.Placement) -> ops.Order | None:
        async for listed in self._book(placement.account_id):
            for order in listed.orders:
                if order.order_id == placement.order_id:
                    found: ops.Order = order
                    return found
        return None

    async def _book(self, account_id: str = "") -> AsyncIterator[ops.ListOrdersResult]:
        """The book's orders in this plugin's scope, or in one account, page
        by page to the last: the book answers a page at a time."""
        cursor = ""
        while True:
            listed = await self.list_orders(account_id=account_id, cursor=cursor)
            yield listed
            if not listed.next_cursor or listed.next_cursor == cursor:
                return
            cursor = listed.next_cursor

    # ── Hearing ─────────────────────────────────────────────────────────

    # The deliveries come one at a time, so a handler that waited would keep a
    # stop behind it unheard: each is noted, and taken up by the running
    # Trader once it is free, or here where it is free and not running.

    async def on_placement_changed(self, heard: Any) -> None:
        placement: ops.Placement = heard.message.placement
        if placement.connectivity_instance_id != self.me or not self.started.is_set():
            return
        self._heard[placement.placement_id] = placement
        await self._take_up_now()

    async def on_execution_recorded(self, heard: Any) -> None:
        """An execution this plugin reported, as the book recorded it
        (contract v23): an accept's placement adopted where the placement's
        delivery has not come yet; a DK said, the venue told nothing."""
        execution: ops.Execution = heard.message.execution
        held = self.watched.orders.get(execution.venue_order_id)
        if held is None or not self.started.is_set():
            return
        if execution.state == ops.EXECUTION_STATE_DONT_KNOW:
            log.info(
                "%s: %s answered DK (%s): the venue takes no acknowledgement, so it is "
                "told nothing; a later fill is reported on no placement again",
                held.venue_order_id,
                execution.execution_id,
                ops.DkReason.Name(execution.dk_reason),
            )
        elif (
            execution.state == ops.EXECUTION_STATE_MATCHED
            and execution.placement_id
            and not held.adopted
        ):
            self._heard.setdefault(
                execution.placement_id,
                ops.Placement(
                    placement_id=execution.placement_id,
                    order_id=execution.order_id,
                    account_id=execution.account_id,
                    connectivity_instance_id=self.me,
                    venue_order_id=execution.venue_order_id,
                    venue_account_code=held.code,
                    status=ops.PlacementStatus(state=ops.PLACEMENT_STATE_FILLED),
                ),
            )
            await self._take_up_now()

    async def on_trading_instruction_changed(self, heard: Any) -> None:
        # In force at once, before the start is over too, and a stop's cancels
        # sent, whatever the Trader waits on meanwhile.
        self._hold(heard.message.instruction)
        if not self.started.is_set():
            return
        await self._under_stops()
        await self._take_up_now()

    def _stream_opened(self) -> None:
        self._reread = True
        self._awake.set()

    async def _take_up_now(self) -> None:
        if self._running or self._lock.locked():
            self._awake.set()
            return
        async with self._lock:
            await self._take_up()
            await self._settle()

    async def _take_up(self) -> None:
        """What was heard, worked on; what fails is kept for the next poll."""
        if self._reread:
            try:
                await self._read_instructions()
                self._settled("instructions")
            except MeridianError as failed:
                self._name(
                    "instructions", "", f"the instructions were not read: {said(failed)}"
                )
        if self._unstopped:
            # A start sent no cancel: a stop's go before anything else does.
            self._unstopped = False
            await self._under_stops()
        await self._release_held()
        for pid in list(self._heard):
            # As last heard: a later copy may have come while another was
            # worked on.
            placement = self._heard.pop(pid, None)
            if placement is None:
                continue
            try:
                await self._resume(placement, None)
                if pid not in self._heard:
                    self._settled("placement", pid)
            except BaseException as failed:
                self._heard.setdefault(pid, placement)
                self._name("placement", pid, f"not taken up: {said(failed)}")
                if not isinstance(failed, MeridianError):
                    raise

    async def _settle(self) -> None:
        """What every act and read ends with: each order held to the stops,
        and the book told of the cancels they made."""
        await self._under_stops()
        await self._telling.tell_new()
        self._show_error()

    @staticmethod
    def _key(instruction: ops.TradingInstruction) -> tuple[Any, ...]:
        target = instruction.target
        return (
            target.all_accounts,
            target.account_id,
            target.instance_id,
            target.subject,
            target.service_account_id,
            instruction.setter_level,
        )

    async def _read_instructions(self) -> None:
        """Every instruction in force, to the last page; one held that the
        read has passed and does not list was lifted."""
        listed: set[tuple[Any, ...]] = set()
        cursor, reached = "", dict[str, int]()
        while True:
            read = await self.list_trading_instructions(cursor=cursor)
            for instruction in read.instructions:
                listed.add(self._key(instruction))
                self._hold(instruction)
            reached = {p.partition: p.sequence for p in read.watermark.partitions}
            if not read.next_cursor or read.next_cursor == cursor:
                break
            cursor = read.next_cursor
        for key in self.instructions.keys() - listed:
            at = self._instructed.get(key)
            if at is not None and 0 < at.sequence <= reached.get(at.partition, 0):
                del self.instructions[key]
        self._reread = False

    def _hold(self, instruction: ops.TradingInstruction) -> None:
        key, at = self._key(instruction), instruction.last_change
        before = self._instructed.get(key)
        same = before is not None and before.partition == at.partition
        if before is not None and same and 0 < at.sequence < before.sequence:
            return
        self._instructed[key] = at
        if instruction.value in HOLDING:
            self.instructions[key] = instruction
        else:
            self.instructions.pop(key, None)

    def _covers(self, instruction: ops.TradingInstruction, account_id: str) -> bool:
        """Whether an instruction binds this plugin's placements in an
        account: on All accounts, this instance, or the account. One aimed at
        a person or a service account binds the plugins acting for them."""
        target = instruction.target
        if target.subject or target.service_account_id:
            return False
        if target.instance_id and target.instance_id != self.me:
            return False
        if target.account_id:
            return target.account_id == account_id
        return target.all_accounts or target.instance_id == self.me

    def in_force(self, account_id: str) -> ops.TradingInstruction | None:
        binding = [i for i in self.instructions.values() if self._covers(i, account_id)]
        binding.sort(key=lambda i: i.value != ops.TRADING_INSTRUCTION_VALUE_STOP)
        return binding[0] if binding else None

    def _stopped(self, account_id: str) -> bool:
        binding = self.in_force(account_id)
        return binding is not None and binding.value == ops.TRADING_INSTRUCTION_VALUE_STOP

    async def _stop_on(self, worked: Worked) -> ops.TradingInstruction | None:
        """The stop that binds a placement's account. Where its account is not
        known, nor can be read, any stop does."""
        stops = [
            i
            for i in self.instructions.values()
            if i.value == ops.TRADING_INSTRUCTION_VALUE_STOP
        ]
        if stops and not worked.account_id:
            with contextlib.suppress(MeridianError):
                order = await self._order_of(ops.Placement(order_id=worked.order_id))
                worked.account_id = str(order.account_id) if order is not None else ""
        account = worked.account_id
        return next((i for i in stops if self._covers(i, account or i.target.account_id)), None)

    async def _under_stops(self) -> None:
        """A stop is a standing state: while one binds an account, each order
        known to work there has a cancel the venue has taken, or one is asked
        for now, the first time or again."""
        for worked in list(self.working.values()):
            await self._under_stop(worked)

    async def _cancel_again(self) -> None:
        """Each cancel the `ems` asked for that the venue did not answer, or
        whose order the venue has replaced since, asked for again. Where a
        stop binds the order, the stop's own is asked (`_under_stop`)."""
        for worked in list(self.working.values()):
            if _to_cancel(worked) and await self._stop_on(worked) is None:
                await self._cancel(worked, cause=None, reason="")

    async def _under_stop(self, worked: Worked) -> None:
        """One order held to the stops. The book is told by whoever holds the
        Trader (`_settle`), never here: a stop does not wait for it."""
        stop, pid = await self._stop_on(worked), worked.placement_id
        outside = self.watched.orders.get(worked.venue_order_id)
        if outside is not None and outside.over:
            stop = None
        if stop is None or worked.ended or worked.ending:
            self._settled("stop", pid)
        asked = worked.cancel_asked or worked.cancel_sent
        if worked.ended or worked.ending or not asked:
            self._settled("cancel", pid)
        while stop is not None and worked.venue_order_id:
            order = worked.venue_order_id
            if (
                worked.ended
                or worked.ending
                or worked.cancel_sent
                or worked.cancelling == order
            ):
                return
            await self._cancel(worked, cause=stop.entry, reason="a stop is in force")
            if worked.venue_order_id == order:
                return

    async def _release_held(self) -> None:
        """Each placement held back that no instruction binds now, read from
        the book as it stands and taken up; one not read stays held."""
        for pid, placement in list(self.held.items()):
            if self._unsafe or self.in_force(placement.account_id) is not None:
                # Not read once, when nothing held it: held for that no more.
                self._settled("placement", pid)
                continue
            try:
                order = await self._order_of(placement)
            except MeridianError as failed:
                self._name("placement", pid, f"held until it is read: {said(failed)}")
                continue
            self.held.pop(pid, None)
            self._heard.setdefault(pid, _current(order, placement))

    # ── Sending ─────────────────────────────────────────────────────────

    async def on_queued(self, placement: ops.Placement, order: ops.Order | None) -> None:
        """A queued placement naming this instance: held, rejected, or sent."""
        pid = placement.placement_id
        if pid in self._sent:
            # Sent before this process: asked about, never sent again --
            # under a stop too, which cancels its order once found
            # (`_under_stop`).
            await self._sent_before(placement, order, queued=True)
            return
        if placement.venue_order_id:
            # An accept's, a fill of it taken back: the book opens each one
            # queued, and its fills alone make it filled.
            why = f"not sent: the book names its venue order, {placement.venue_order_id}"
            self._name("queued", pid, why)
            return
        if self._unsafe:
            self.held[pid] = placement
            log.warning("holding %s back: %s", pid, self._unsafe)
            return
        if self._starting:
            self._heard.setdefault(pid, placement)
            return
        if await self._changed_unsent(placement, order):
            return
        if self.in_force(placement.account_id) is not None:
            self.held[pid] = placement
            log.info("holding %s back: trading is paused or stopped", pid)
            return
        if order is None:
            order = await self._order_of(placement)
            if _current(order, placement).status.state != ops.PLACEMENT_STATE_QUEUED:
                # Moved on in the book since it was heard.
                return
        venue = self._venue()
        if order is None or venue is None:
            why = "its order is not in the book's read" if venue else "no venue is set up"
            self._heard.setdefault(pid, placement)
            self._name("placement", pid, f"not sent: {why}")
            return
        code = placement.venue_account_code
        reached = await self._reached(venue)
        if reached is None:
            # Not known to reach none: asked again at the next poll.
            self._heard.setdefault(pid, placement)
            self._name("placement", pid, "not sent: the venue's accounts were not read")
            return
        if code not in reached:
            await self._reject_unsupported(
                venue, placement, "the key reaches no account under this venue account code"
            )
            return
        why = self._unsupported(venue, placement, order)
        if why:
            await self._reject_unsupported(venue, placement, why)
            return
        found = await self.resolve_instrument(instrument_id=order.instrument_id)
        symbol, why = await _symbol(self, found.instrument, venue.source)
        if not symbol:
            await self._reject_unsupported(venue, placement, why)
            return
        if self.in_force(placement.account_id) is not None:
            # Heard while the book was read.
            self.held[pid] = placement
            return
        if await self._changed_unsent(placement, order):
            # Asked for while the book was read.
            return
        # Decided once nothing before its send can fail: a read that did has
        # it looked at again. Nothing is waited for from the look above to here.
        self.decided.add(pid)
        asked = _asked(placement, order, symbol)
        worked = Worked(
            placement_id=pid,
            order_id=order.order_id,
            code=code,
            account_id=placement.account_id,
            instrument_id=order.instrument_id,
            currency=found.instrument.currency or self.default_currency,
            symbol=symbol,
            quantity=as_decimal(placement.quantity),
            limit=asked.limit,
        )
        if placement.placement_type == ops.PLACEMENT_TYPE_RFQ:
            await self._request_quotes(venue, worked, asked, symbol)
            return
        sent_at = self._clock_ns()
        placed = await place_once(
            _Saying(self),
            self._sent,
            pid,
            # Noted beside its send: worked again, it is named as it was sent.
            _noting(self, pid, symbol, lambda: self._ask_once(pid, venue.place, code, asked)),
            source=venue.source,
        )
        if placed.state == "placed" and self.latency is not None:
            self.latency.order_ack(self.session, self._clock_ns() - sent_at)
        if placed.state == "unknown":
            worked.unanswered = True
            worked.said_unknown = True
            self.working[pid] = worked
            return
        if placed.state == "sent_before":
            # Another pod noted it first on the shard's folder: a takeover's
            # lapse. Asked about, never sent again.
            await self._sent_before(placement, order, queued=True)
            return
        if placed.state != "placed":
            return
        record, key = placed.answer, placed.raw_key
        worked.venue_order_id = record.order_id
        self.working[pid] = worked
        await self._report_status(venue, worked, record, key)
        # One heard while it was sent.
        await self._under_stop(worked)

    def _still_asked(self, *read: ops.Placement) -> list[ops.ChangeRequest]:
        """The changes the desk asks for still of a placement, the last one
        asked for last: by the book's records of it as read and by what was
        heard since. The one look before anything is sent, a
        placement, a replace or the acceptance of a quote: the last thing
        before the venue is called, nothing awaited between."""
        pending = ops.CHANGE_REQUEST_OUTCOME_PENDING
        latest: dict[str, ops.ChangeRequest] = {}
        for each in (*read, self._heard.get(read[0].placement_id, read[0])):
            for request in each.change_requests:
                known = latest.get(request.change_request_id)
                if known is None or known.outcome == pending:
                    # One closed stays closed, whatever an older copy says.
                    latest[request.change_request_id] = request
        asked = [r for r in latest.values() if not _by_a_stop(r)]
        late = {r.change_request_id for r in _late(asked)}
        return [
            request
            for request in asked
            if request.outcome == pending
            and request.HasField("placement_change")
            and request.change_request_id not in late
        ]

    async def _changed_unsent(self, placement: ops.Placement, order: ops.Order | None) -> bool:
        """Whether a change is asked for of a placement never sent. Nothing is
        sent then: a cancel is answered here, since no venue holds the order,
        and a replace alone has the placement rejected, to be placed anew.
        Where no raw record can be kept of it, it waits unsent, and named."""
        pid = placement.placement_id
        asked = self._still_asked(placement, _current(order, placement))
        kinds = {request.placement_change.kind for request in asked}
        cancelled = ops.PLACEMENT_CHANGE_KIND_CANCEL in kinds
        if not cancelled and ops.PLACEMENT_CHANGE_KIND_REPLACE not in kinds:
            return False
        why = "a change was asked for before it was sent: place it again"
        if cancelled:
            why = "never sent to the venue: a cancel was asked for before it was"
        venue, key, failed = self._venue(), "", "no raw record was kept"
        if venue is None:
            failed = "no venue is set up"
        else:
            stated = self._offering(venue, placement.venue_account_code, why)
            if cancelled:
                stated = {
                    "call": "stating what was not sent",
                    "why": why,
                    "venue_account_code": placement.venue_account_code,
                }
            try:
                key = await self._call(venue.keep, "unsent" if cancelled else "offered", stated)
            except Exception as raised:
                failed = f"no raw record was kept: {said(raised)}"
        if not key:
            self._heard.setdefault(pid, placement)
            self._name("queued", pid, f"not sent, and its change not answered: {failed}")
            return True
        self.decided.add(pid)
        self.held.pop(pid, None)
        self._settled("queued", pid)
        log.info("%s: %s", pid, why)
        if cancelled:
            await self._say(
                ends=True,
                placement_id=pid,
                event=ops.PLACEMENT_EVENT_CANCELLED,
                raw_record=self._raw(key),
            )
        else:
            await self._say_unsupported(pid, key)
        return True

    async def _sent_before(
        self, placement: ops.Placement, order: ops.Order | None, *, queued: bool = False
    ) -> None:
        """A placement noted as sent before, by an earlier process or by
        another pod: found among the venue's orders, never sent again. One
        the book still holds queued, of which nothing was reported, is said
        outcome unknown, `request unanswered`, once the venue's orders read
        do not hold it (`_read_orders`): the noting pod's send may have
        failed, or its report been fenced."""
        pid = placement.placement_id
        worked = await self._worked(placement, order)
        if worked is not None:
            worked.said_unknown = _unknown_in_book(placement)
            if worked.rfq_request:
                worked.unanswered = False
            elif queued:
                self._unanswered(worked, placement)
            else:
                worked.unanswered = True
            self.working[pid] = worked
            self.decided.add(pid)

    def _unanswered(self, worked: Worked, placement: ops.Placement) -> None:
        """A placement whose venue order is not known: looked for by its
        client order ID, and said outcome unknown once (0.37.0) should the
        venue's orders not hold it -- unless the book shows it said, or this
        shard's folder notes it said, by this pod or another."""
        worked.unanswered = True
        said = _unknown_in_book(placement)
        worked.said_unknown = worked.said_unknown or said
        worked.unreported = not said and _said_unknown(worked.placement_id) not in self._sent

    def placement_types(self, venue: Venue, code: str) -> tuple[int, ...]:
        """The placement types the venue takes on an account (contract v27,
        W11.20): DMA, and those its adapter states; none on a read-only
        account."""
        if not self.trading_on(code):
            return ()
        stated = getattr(venue, "placement_types", None)
        extra = tuple(stated(code)) if callable(stated) else ()
        return tuple(sorted({ops.PLACEMENT_TYPE_DMA, *extra}))

    def _unsupported(self, venue: Venue, placement: ops.Placement, order: ops.Order) -> str:
        code = placement.venue_account_code
        if not self.trading_on(code):
            return "trading is not enabled on the account: it is read-only"
        kind = placement.placement_type or ops.PLACEMENT_TYPE_DMA
        if kind not in self.placement_types(venue, code):
            return "the account's catalogue lists no such placement type"
        if kind == ops.PLACEMENT_TYPE_RFQ and not callable(
            getattr(venue, "request_quotes", None)
        ):
            return "the venue takes no request for quote from this plugin"
        if placement.HasField("strategy") and placement.strategy.kind:
            return "the venue works no strategy for the platform: the ems works strategies"
        if order.side not in venue.sides:
            return "the venue takes no such side"
        offered = dict(venue.catalogue(code))
        if order.order_type not in offered:
            return "the account's catalogue lists no such order type"
        tif = placement.time_in_force or order.time_in_force
        if tif not in offered[order.order_type]:
            return "the account's catalogue lists no such time in force for the order type"
        return ""

    async def _reject_unsupported(
        self, venue: Venue, placement: ops.Placement, why: str
    ) -> None:
        self.decided.add(placement.placement_id)
        stated = self._offering(venue, placement.venue_account_code, why)
        key = await self._kept(venue, placement.placement_id, stated)
        log.info("rejected %s unsupported: %s", placement.placement_id, why)
        await self._say_unsupported(placement.placement_id, key)

    async def _kept(self, venue: Venue, pid: str, stated: Json) -> str:
        """The key of the raw record of why nothing is sent, "" where none can
        be kept: a disk full, say, ends no poll, and the rejection is told,
        its record unkept."""
        try:
            return str(await self._call(venue.keep, "offered", stated))
        except Exception as failed:
            log.warning("%s: no raw record was kept: %s", pid, said(failed))
            return ""

    def _offering(self, venue: Venue, code: str, why: str) -> Json:
        """What the raw record of a placement rejected `unsupported` states."""
        return {
            "call": "stating what the venue offers",
            "stated": {
                "why": why,
                "venue_account_code": code,
                "trading_enabled": self.trading_on(code),
                "catalogue": [
                    {
                        "order_type": ops.OrderType.Name(t),
                        "times_in_force": [ops.TimeInForce.Name(each) for each in tifs],
                    }
                    for t, tifs in self.catalogue_of(venue, code)
                ],
            },
        }

    async def _say_unsupported(self, pid: str, key: str) -> None:
        await self._say(
            ends=True,
            placement_id=pid,
            event=ops.PLACEMENT_EVENT_REJECTED,
            rejection_reason=ops.REJECTION_REASON_UNSUPPORTED,
            raw_record=self._raw(key),
        )

    async def _worked(self, placement: ops.Placement, order: ops.Order | None) -> Worked | None:
        order = order if order is not None else await self._order_of(placement)
        venue = self._venue()
        if order is None or venue is None:
            return None
        found = await self.resolve_instrument(instrument_id=order.instrument_id)
        limit = _limit_of(placement, order)
        worked = Worked(
            placement_id=placement.placement_id,
            order_id=order.order_id,
            code=placement.venue_account_code,
            instrument_id=order.instrument_id,
            currency=(found.instrument.currency if found.found else "")
            or self.default_currency,
            venue_order_id=placement.venue_order_id,
            # As it was sent: never named again, by a ticker or the hook.
            symbol=_symbol_noted(self, placement.placement_id, found, venue.source),
            account_id=placement.account_id,
            quantity=as_decimal(placement.quantity),
            limit=None if limit is None else as_decimal(limit.amount),
            unlike=True,
            # A status not mapped that the book holds said: said no more
            # while the venue says it still.
            unknown=_status_in_book(placement),
            refusals=sum(
                request.outcome == ops.CHANGE_REQUEST_OUTCOME_REJECTED
                for request in placement.change_requests
            ),
            changes={
                request.change_request_id
                for request in placement.change_requests
                if request.outcome != ops.CHANGE_REQUEST_OUTCOME_PENDING
            },
            found={
                request.change_request_id
                for request in placement.change_requests
                if request.outcome == ops.CHANGE_REQUEST_OUTCOME_PENDING
            },
        )
        if any(
            _by_a_stop(request) and request.outcome == ops.CHANGE_REQUEST_OUTCOME_PENDING
            for request in placement.change_requests
        ):
            # A process before this one told the book of it: a refusal of the
            # cancel is still to end it.
            worked.stopped = Fact(placement.placement_id)
        # The book closes every replace open as applied, one never sent too;
        # taken as replaced, it is asked for again rather than told unasked.
        worked.replaced = bool(
            {*placement.venue_order_ids} - {placement.venue_order_id}
        ) or any(
            request.outcome == ops.CHANGE_REQUEST_OUTCOME_APPLIED
            and request.placement_change.kind == ops.PLACEMENT_CHANGE_KIND_REPLACE
            for request in placement.change_requests
        )
        worked._before = {
            each: None for each in placement.venue_order_ids if each != placement.venue_order_id
        }
        if placement.placement_type == ops.PLACEMENT_TYPE_RFQ:
            # An RFQ worked again (contract v27): its request by the tag it
            # was sent with, and the quotes the book holds.
            worked.rfq_request = placement.placement_id
            worked.quotes = {q.dealer_quote_id: q.quote_id for q in placement.quotes}
            worked.outcomes = {q.quote_id: int(q.outcome) for q in placement.quotes}
            worked.accepted = placement.picked_quote_id if placement.venue_order_id else ""
            worked.others = tuple(
                q.quote_id
                for q in placement.quotes
                if q.quote_id != placement.picked_quote_id
                and q.outcome == ops.PLACEMENT_QUOTE_OUTCOME_OPEN
            )
            worked.quotes_said = (
                worked.outcomes.get(worked.accepted) == ops.PLACEMENT_QUOTE_OUTCOME_ACCEPTED
            )
        return worked

    # ── An RFQ placement (contract v27, W11.40, W11.41) ────────────────

    async def _request_quotes(
        self, venue: Venue, worked: Worked, asked: Asked, keep: str = ""
    ) -> None:
        """The firm's RFQ sent once, as a placement is (`place_once`); its
        quotes read on each poll and recorded on the placement."""
        worked.asked = asked
        requested = await place_once(
            _Saying(self),
            self._sent,
            worked.placement_id,
            _noting(
                self,
                worked.placement_id,
                keep,
                lambda: self._ask_once(
                    worked.placement_id,
                    venue.request_quotes,  # type: ignore[attr-defined]
                    worked.code,
                    asked,
                ),
            ),
            source=venue.source,
        )
        if requested.state in ("unknown", "sent_before"):
            # Its quotes are read by the placement's ID, the tag it was sent
            # with; the request is never sent again -- nor where another pod
            # noted it first on the shard's folder (a takeover's lapse).
            worked.rfq_request = worked.placement_id
            worked.said_unknown = requested.state == "unknown"
            self.working[worked.placement_id] = worked
            return
        if requested.state != "placed":
            return
        worked.rfq_request = str(requested.answer or worked.placement_id)
        self.working[worked.placement_id] = worked
        await self._quotes(venue, worked)

    async def _dealer(self, venue: Venue, dealer: str) -> str:
        """A dealer's venue master ID, by its code at the venue; reported
        missing, once, where the deployment holds none."""
        held = self._dealers.get(dealer)
        if held is not None:
            return held
        identifier = ops.Identifier(scheme="symbol", value=dealer, source=venue.source)
        now = _ns(self._now())
        found = await self.resolve_venue(identifiers=[identifier], as_of_ns=now)
        venue_id = found.venue.venue_id if found.found else ""
        if not venue_id:
            await self.report_missing_venue(
                source=venue.source,
                identifiers=[identifier],
                as_of_ns=now,
                reason=found.miss_reason or ops.MISS_REASON_NOT_FOUND,
                observed_at_ns=now,
            )
        self._dealers[dealer] = venue_id
        return venue_id

    async def _quotes(self, venue: Venue, worked: Worked) -> None:
        """The dealers' quotes on an RFQ placement as the venue states them
        now: each new one recorded open, and each later outcome -- expired,
        withdrawn -- recorded once (W11.40). A quote whose dealer the
        deployment does not hold is not recorded, its dealer reported."""
        read = getattr(venue, "quotes", None)
        if not callable(read) or worked.accepted or worked.ended:
            return
        try:
            quotes, key = await self._call(read, worked.code, worked.rfq_request)
        except (VenueRefused, VenueUnanswered) as failed:
            self._name(
                "quotes", worked.placement_id, f"its quotes were not read: {said(failed)}"
            )
            return
        passed_over = ""
        outcome_of = {
            "open": ops.PLACEMENT_QUOTE_OUTCOME_OPEN,
            "expired": ops.PLACEMENT_QUOTE_OUTCOME_EXPIRED,
            "withdrawn": ops.PLACEMENT_QUOTE_OUTCOME_WITHDRAWN,
        }
        for quote in quotes:
            outcome = outcome_of.get(quote.status)
            if outcome is None:
                passed_over = f"a quote's status {quote.status!r} is not mapped"
                continue
            quote_id = worked.quotes.get(quote.dealer_quote_id, "")
            if quote_id and worked.outcomes.get(quote_id) == outcome:
                continue
            raw = self._raw(quote.raw_key or key)
            if quote_id:
                passed_over = (
                    await self._quote_told(
                        worked,
                        f"quote:{quote_id}:{outcome}",
                        quote_id=quote_id,
                        outcome=outcome,
                        raw_record=raw,
                    )
                    or passed_over
                )
                continue
            dealer_id = await self._dealer(venue, quote.dealer)
            side = venue.sides_said.get(quote.side, 0)
            if not dealer_id or not side:
                passed_over = f"a quote's dealer {quote.dealer!r} or side is not known"
                continue
            passed_over = (
                await self._quote_told(
                    worked,
                    f"quote:{worked.placement_id}:{quote.dealer_quote_id}",
                    dealer_id=dealer_id,
                    dealer_quote_id=quote.dealer_quote_id,
                    side=cast(Any, side),
                    price=Money(quote.price, worked.currency),
                    quantity=quote.quantity,
                    received_at_ns=_ns(quote.received_at or self._now()),
                    valid_until_ns=_ns(quote.valid_until) if quote.valid_until else 0,
                    outcome=outcome,
                    raw_record=raw,
                )
                or passed_over
            )
        if passed_over:
            self._name("quotes", worked.placement_id, passed_over)
        else:
            self._settled("quotes", worked.placement_id)

    async def _quote_told(self, worked: Worked, key: str, **asked: Any) -> str:
        """A quote, or a later outcome of one, reported: as first asked until
        the book answers, since it holds what it recorded under that key. Why
        it was not, else ""; it holds up no other."""
        asked = worked.quotes_asked.setdefault(key, asked)
        try:
            done = await self.report_placement_quote(
                placement_id=worked.placement_id, **asked, idempotency_key=key
            )
        except MeridianError as failed:
            return f"a quote was not recorded: {said(failed)}"
        del worked.quotes_asked[key]
        quote_id = asked.get("quote_id", "")
        if not quote_id:
            dealers = asked["dealer_quote_id"]
            quote_id = next(
                (q.quote_id for q in done.placement.quotes if q.dealer_quote_id == dealers), ""
            )
            if not quote_id:
                return ""
            worked.quotes[dealers] = quote_id
        worked.outcomes[quote_id] = asked["outcome"]
        return ""

    async def _picked(self, placement: ops.Placement, worked: Worked) -> None:
        """The quote its `ems` picked (W11.41): the acceptance sent once, the
        order it made worked as any placement's, the picked quote recorded
        accepted and every other open one not picked."""
        venue = self._venue()
        accept = getattr(venue, "accept_quote", None) if venue is not None else None
        picked = placement.picked_quote_id
        if not picked or worked.accepted or venue is None or not callable(accept):
            return
        dealer_quote_id = next((d for d, q in worked.quotes.items() if q == picked), "")
        quote = next((q for q in placement.quotes if q.quote_id == picked), None)
        if not dealer_quote_id and quote is not None:
            dealer_quote_id = quote.dealer_quote_id
        if not dealer_quote_id or quote is None:
            return
        worked.others = tuple(
            other.quote_id
            for other in placement.quotes
            if other.quote_id != picked and other.outcome == ops.PLACEMENT_QUOTE_OUTCOME_OPEN
        )
        if self.in_force(placement.account_id) is not None:
            self.held[worked.placement_id] = placement
            log.info("%s: not accepted yet: trading is held", worked.placement_id)
            return
        noted = f"accept:{worked.placement_id}:{picked}"
        if worked.asked is None and not worked.symbol and noted not in self._sent:
            # Never accepted under no symbol: the symbol its request was sent
            # under is not known (0.38.2).
            if not worked.no_symbol:
                log.warning("%s: not accepted, its symbol not known", worked.placement_id)
            worked.no_symbol = True
            return
        asked, order = worked.asked, None
        if asked is None and noted not in self._sent:
            order = await self._order_of(placement)
            if order is None or self.in_force(placement.account_id) is not None:
                self.held[worked.placement_id] = placement
                return
            asked = _asked(placement, order, worked.symbol)
        if noted not in self._sent and self._still_asked(placement, _current(order, placement)):
            # Named with the change (`_asked_to_change`).
            log.info("%s: not accepted: a change is asked for", worked.placement_id)
            return
        # The acceptance makes the venue's order, so it is noted as a send is
        # (0.37.0): never sent again after a restart, nor by a second pod in
        # a takeover's lapse; its order is then found by the placement's ID,
        # and said outcome unknown once while it is not. Accepted once noted:
        # a note that fails leaves the pick to be heard again.
        if asked is None or noted in self._sent or not self._sent.note(noted):
            worked.accepted = picked
            self._unanswered(worked, placement)
            return
        worked.accepted = picked
        self._settled("change", worked.placement_id)
        taking = VenueQuote(
            dealer=quote.dealer_id,
            dealer_quote_id=dealer_quote_id,
            side=venue.sides.get(quote.side, ""),
            price=as_decimal(quote.price.amount),
            quantity=as_decimal(quote.quantity) if quote.HasField("quantity") else None,
        )
        try:
            record, key = await self._ask_once(
                worked.placement_id, accept, worked.code, worked.rfq_request, taking, asked
            )
        except VenueRefused as refused:
            expired = ops.PLACEMENT_QUOTE_OUTCOME_EXPIRED
            await self._say_quote(worked, picked, expired, "refused", refused.raw_key)
            return
        except VenueUnanswered:
            self._unanswered(worked, placement)
            return
        worked.venue_order_id = record.order_id
        await self._quote_outcomes(worked, key)
        await self._report_status(venue, worked, record, key)

    async def _quote_outcomes(self, worked: Worked, key: str) -> None:
        """The picked quote recorded accepted and every other open one not
        picked, once its acceptance answered, or once its order is found: in
        their turn among what the book is told of the placement."""
        worked.quotes_said = True
        accepted = ops.PLACEMENT_QUOTE_OUTCOME_ACCEPTED
        await self._say_quote(worked, worked.accepted, accepted, "accepted", key)
        for other in worked.others:
            not_picked = ops.PLACEMENT_QUOTE_OUTCOME_NOT_PICKED
            await self._say_quote(worked, other, not_picked, "not-picked", key)

    async def _say_quote(
        self, worked: Worked, quote_id: str, outcome: int, word: str, key: str
    ) -> None:
        """What became of a quote, told the book as an event is (`_say`)."""
        fact = self._telling.place(worked.placement_id)
        fact.act = "report_placement_quote"
        fact.asked = dict(
            placement_id=worked.placement_id,
            quote_id=quote_id,
            outcome=outcome,
            raw_record=self._raw(key),
            idempotency_key=f"quote:{quote_id}:{word}",
        )
        await self._telling.tell(worked.placement_id)

    # ── Changing: a cancel or a replace ─────────────────────────────────

    async def _asked_to_change(
        self, placement: ops.Placement, order: ops.Order | None, worked: Worked
    ) -> None:
        held = _current(order, placement)
        self._superseded(held, worked)
        # One the book closed before something else was asked for is not
        # asked for again.
        worked.cancel_asked = worked.cancel_asked and not _cancel_passed(held)
        self._settled("early", worked.placement_id)
        pending = [
            request
            for request in placement.change_requests
            if request.outcome == ops.CHANGE_REQUEST_OUTCOME_PENDING
            and request.HasField("placement_change")
            and request.change_request_id not in worked.changes
            and not _by_a_stop(request)
        ]
        # A request for quotes, or one whose acceptance the venue refused.
        no_order = worked.rfq_request and not (worked.venue_order_id or worked.unanswered)
        if worked.ended or no_order:
            self._settled("change", worked.placement_id)
        short = worked.ended == "filled" and worked.filled < worked.quantity
        if pending and short:
            named = ", ".join(request.change_request_id for request in pending)
            why = f"is not sent: the venue's order is filled at {worked.filled}, and the book's"
            why = f"{named} {why} placement is for {worked.quantity}: look at both"
            self._name("late", worked.placement_id, why)
        else:
            self._settled("late", worked.placement_id)
        if not pending or worked.ended:
            return
        if no_order:
            named = ", ".join(request.change_request_id for request in pending)
            why = "is not answered: the venue holds a request for quotes, and no order"
            why = f"{named} {why}; no quote is accepted while it is open"
            self._name("change", worked.placement_id, why)
            return
        if not worked.acknowledged or not worked.venue_order_id:
            # Answered once the venue has acknowledged the order: the book
            # delivers the placement again with its acknowledgement.
            named = ", ".join(request.change_request_id for request in pending)
            why = f"{named} is not sent yet: the book has no acknowledgement of its order"
            self._name("early", worked.placement_id, why)
            return
        kinds = [request.placement_change.kind for request in pending]
        if order is None and ops.PLACEMENT_CHANGE_KIND_CANCEL not in kinds:
            # Read before the change is taken as heard: a read that fails has
            # it heard again.
            order = await self._order_of(placement)
        if ops.PLACEMENT_CHANGE_KIND_CANCEL not in kinds and self._stopped(worked.account_id):
            self.held[worked.placement_id] = placement
            log.info("%s: not replaced: a stop is in force", worked.placement_id)
            return
        asked = {request.change_request_id for request in pending}
        if ops.PLACEMENT_CHANGE_KIND_CANCEL in kinds:
            worked.changes |= asked
            waited, worked.waits = worked.waits, False
            self._settled("change", worked.placement_id)
            replaces = {
                request.change_request_id: request
                for request in pending
                if request.placement_change.kind == ops.PLACEMENT_CHANGE_KIND_REPLACE
            }
            worked.unsent.update(replaces)
            if waited:
                # Named as waiting until now. Else once the cancel is refused,
                # the order working on.
                self._say_unsent(worked)
            worked.cancel_asked = True
            if not worked.cancel_sent:
                await self._cancel(worked, cause=None, reason="")
            return
        if ops.PLACEMENT_CHANGE_KIND_REPLACE in kinds:
            await self._to_replace(placement, order, worked)
        else:
            worked.changes |= asked

    def _superseded(self, held: ops.Placement, worked: Worked) -> None:
        """Each replace open in the book that a change asked for later was
        refused after: the book closes only the last with a refusal, and the
        later was what the desk wanted. None is sent, by this process or one
        after it; each is named for as long as the book shows it open."""
        asked = [r for r in held.change_requests if not _by_a_stop(r)]
        late = {request.change_request_id: request for request in _late(asked)}
        # One this process took up before was sent, or is among them already.
        worked.unsent.update((e, r) for e, r in late.items() if e not in worked.changes)
        worked.changes.update(late)
        at_venue = worked.replacing.request if worked.replacing is not None else ""
        worked.late = late.keys() - {at_venue}
        named = ", ".join(each for each in late if each != at_venue)
        if named and not worked.ended:
            why = "stays open in the book, and the venue is asked for it no more:"
            why = f"{named} {why} a change after it was refused"
            self._name("superseded", worked.placement_id, why)
        else:
            self._settled("superseded", worked.placement_id)
        closed = {
            request.change_request_id: request
            for request in asked
            if request.outcome != ops.CHANGE_REQUEST_OUTCOME_PENDING
            and request.placement_change.kind == ops.PLACEMENT_CHANGE_KIND_REPLACE
            and request.change_request_id not in worked.changes
        }
        if closed and worked.waits:
            worked.waits = False
            self._settled("change", worked.placement_id)
        worked.changes.update(closed)
        if worked.venue_order_id:
            worked.unsent.update(closed)
        self._say_unsent(worked)

    def _say_unsent(self, worked: Worked) -> None:
        """The book closes every replace open with the first one's report, and
        the last change open with a refusal, whichever the venue answered: one
        closed so was never sent, and reads applied, or refused."""
        named = [each for each in worked.unsent if each not in worked.late]
        says = []
        if new := ", ".join(each for each in named if each not in worked.found):
            says.append(
                f"{new} was not sent: a cancel or a later replace went in its place, or"
            )
            says.append("the book closed it with another; ask again for what is still wanted")
        if found := ", ".join(each for each in named if each in worked.found):
            also = "; " if new else ""
            says.append(f"{also}{found} was asked for before this process started, and is not")
            says.append("sent by it: look at the order, and ask again for what is still wanted")
        if says and not worked.ended:
            self._name("unsent", worked.placement_id, " ".join(says))
        else:
            self._settled("unsent", worked.placement_id)

    async def _to_replace(
        self, heard: ops.Placement, order: ops.Order | None, worked: Worked
    ) -> None:
        """The last replace asked for and not closed since, sent once the one
        before it is answered and told the book, and the venue's order read;
        until then heard again at each poll, and named."""
        pid = worked.placement_id
        # The book's own record where it holds the request: what was heard is
        # older, and the book may have closed one since.
        held = _current(order, heard)
        self._superseded(held, worked)
        known = {request.change_request_id for request in held.change_requests}
        requests = [(held, request) for request in held.change_requests] + [
            (heard, request)
            for request in heard.change_requests
            if request.change_request_id not in known
        ]
        requests = [
            (placement, request)
            for placement, request in requests
            if request.placement_change.kind == ops.PLACEMENT_CHANGE_KIND_REPLACE
            and request.change_request_id not in worked.changes
        ]
        worked.waits = False
        venue = self._venue()
        if not requests:
            return
        if venue is None or order is None:
            why = "its order is not in the book's read" if venue else "no venue is set up"
            self._waits_for(heard, worked, requests, why)
            return
        placement, request = requests[-1]
        worked.quantity = worked.quantity or as_decimal(placement.quantity)
        why = self._change_owed(worked)
        if not why and (why := self._not_offered(venue, worked, placement, order, request)):
            worked.changes.update(request.change_request_id for _, request in requests)
            worked.unsent.update((r.change_request_id, r) for _, r in requests[:-1])
            await self._not_replaced(venue, worked, why)
            return
        listed: _Listed | None = None
        if not why:
            listed, why = await self._listed(venue, worked)
            if self._stopped(worked.account_id):
                # Set while the orders were read: a stop waits for nothing.
                self.held[pid] = heard
                log.info("%s: not replaced: a stop is in force", pid)
                return
            asked = self._still_asked(held, heard)
            if not asked or asked[-1].change_request_id != request.change_request_id:
                # Asked for, or closed, while the orders were read: what was
                # heard is taken up next.
                listed, why = None, "a later change is taken up first"
        if listed is None:
            self._waits_for(heard, worked, requests, why)
            return
        worked.changes.update(request.change_request_id for _, request in requests)
        self._settled("change", pid)
        # The last goes alone, and says nothing of what it leaves out.
        worked.unsent.update((r.change_request_id, r) for _, r in requests[:-1])
        worked.unsent = {
            each: earlier
            for each, earlier in worked.unsent.items()
            if _leaves_out(request.placement_change, earlier.placement_change)
        }
        self._say_unsent(worked)
        await self._replace(venue, placement, order, worked, request, listed)

    def _waits_for(
        self,
        heard: ops.Placement,
        worked: Worked,
        requests: Sequence[tuple[ops.Placement, ops.ChangeRequest]],
        why: str,
    ) -> None:
        """Replaces not sent yet: named, and taken up again at the next poll."""
        named = ", ".join(request.change_request_id for _, request in requests)
        self._heard.setdefault(worked.placement_id, heard)
        worked.waits = True
        self._name("change", worked.placement_id, f"{named} is not sent yet: {why}")

    def _change_owed(self, worked: Worked) -> str:
        """Why no figure can be worked out for a replace yet, else ""."""
        if worked.replacing is not None:
            return f"the venue has not answered {worked.replacing.request}"
        told = (ops.PLACEMENT_EVENT_REPLACED, ops.PLACEMENT_EVENT_RESTATED)
        owed = self._telling.waiting.get(worked.placement_id, ())
        if any((fact.asked or {}).get("event") in told for fact in owed):
            return "the book has not answered the last change"
        if worked.pending:
            return "the book has not answered a fill of its order"
        return ""

    async def _listed(self, venue: Venue, worked: Worked) -> tuple[_Listed | None, str]:
        """The venue's order as it lists it now, read just before it is
        changed; else why it cannot be."""
        try:
            orders, key = await self._call(venue.orders, worked.code)
        except Exception as failed:
            return None, f"the venue's orders were not read: {said(failed)}"
        by_id = {order.order_id: order for order in orders}
        record = by_id.get(worked.venue_order_id)
        if record is None:
            return None, "the venue does not list its order"
        if venue.statuses.get(record.status) in (*ENDING, REPLACED):
            return None, f"the venue lists its order {record.status}"
        if None not in (record.updated_at, worked.seen) and record.updated_at < worked.seen:
            return None, "the venue lists its order as it stood before it was last read"
        return _Listed(record, key, self._filled_before(worked, by_id)), ""

    @staticmethod
    def _tif(placement: ops.Placement, order: ops.Order) -> int:
        """The time in force an order works at: the last one a replace changed
        it to, which the book keeps on the request alone, else its first."""
        for request in reversed(placement.change_requests):
            change = request.placement_change
            if (
                request.outcome == ops.CHANGE_REQUEST_OUTCOME_APPLIED
                and change.kind == ops.PLACEMENT_CHANGE_KIND_REPLACE
                and change.time_in_force
            ):
                return change.time_in_force
        return placement.time_in_force or order.time_in_force

    def _not_offered(
        self,
        venue: Venue,
        worked: Worked,
        placement: ops.Placement,
        order: ops.Order,
        request: ops.ChangeRequest,
    ) -> str:
        tif = request.placement_change.time_in_force or self._tif(placement, order)
        if tif in dict(self.catalogue_of(venue, worked.code)).get(order.order_type, ()):
            return ""
        return "the account's catalogue lists no such time in force for the order type"

    async def _cancel(
        self, worked: Worked, *, cause: ops.EntryMeta | None, reason: str
    ) -> None:
        venue = self._venue()
        if venue is None or not worked.venue_order_id:
            return
        order, first, pid = worked.venue_order_id, not worked._before, worked.placement_id
        # A stop's request has its place before the venue is asked, so a
        # cancel it makes is told after it.
        fact = None if cause is None else self._telling.place(pid)
        worked.cancelling, worked.refused_first, taken, why = order, False, False, ""
        try:
            await self._call(venue.cancel, worked.code, order)
            taken = not worked.refused_first
        except VenueRefused as refused:
            why = f"the venue refused its cancel: {said(refused)}"
            log.info("%s: %s", pid, why)
            if cause is None and worked.cancel_asked:
                # The venue refused the cancel the `ems` asked for: the
                # request ends refused, as a venue's OrderCancelReject. A
                # stop's cancel refused is no fact.
                worked.cancel_asked = False
                await self._change_refused(
                    venue, worked, refused.code, refused.text, refused.raw_key
                )
        except VenueUnanswered as lost:
            # The venue's next answer says what became of the order.
            why = f"its cancel was not answered: {said(lost)}"
            log.info("%s: %s", pid, why)
        except Exception as failed:
            why = f"its cancel failed: {said(failed)}"
            log.warning("%s: %s", pid, why)
        finally:
            if worked.cancelling == order:
                worked.cancelling = ""
            if fact is not None and not taken:
                self._telling.give_up(fact)
        if taken and worked.venue_order_id == order:
            worked.cancel_sent, worked.cancel_polls = True, 0
            self._settled("stop", pid)
            self._settled("cancel", pid)
        elif cause is not None and not taken:
            why = why or "the venue refused its cancel"
            self._name("stop", pid, f"works under a stop: {why}; asked again")
        elif worked.cancel_asked:
            self._name("cancel", pid, f"{why or 'its order was replaced'}; asked again")
        if taken and cause is not None and fact is not None:
            # Under the order's own key: a new order the venue made of it, or
            # another cancel after one the venue refused, is another request.
            key = f"stop:{cause.entry_id}:{pid}" + ("" if first else f":{order}")
            fact.act = "request_placement_change"
            fact.asked = dict(
                placement_id=pid,
                change=PlacementChange(kind=ops.PLACEMENT_CHANGE_KIND_CANCEL),
                reason=reason,
                cause=ops.EntryMeta(entry_id=cause.entry_id),
                idempotency_key=f"{key}:{worked.refusals}" if worked.refusals else key,
            )
            worked.stopped = fact

    async def _replace(
        self,
        venue: Venue,
        placement: ops.Placement,
        order: ops.Order,
        worked: Worked,
        request: ops.ChangeRequest,
        listed: _Listed,
    ) -> None:
        """A replace asked of the venue in the figure of its present order,
        and told the book in the placement's total."""
        change, record = request.placement_change, listed.order
        total = as_decimal(change.quantity) if change.HasField("quantity") else worked.quantity
        now_at = _limit_of(placement, order)
        limit = change.limit_price if change.HasField("limit_price") else now_at
        price = None if limit is None else as_decimal(limit.amount)
        held = None if now_at is None else as_decimal(now_at.amount)
        tif = change.time_in_force or self._tif(placement, order)
        if (
            not worked.replaced
            and (total, price) != (worked.quantity, held)
            and record.quantity is not None
            and record.quantity + listed.before == total
            and price in (None, record.limit)
            and tif == self._tif(placement, order)
        ):
            # Taken before, and the book not told (a process before this one
            # asked for it): as one never answered, shown taken in place. Only
            # of an order never replaced, and of a change a listing can show.
            await self._replaced(worked, record, total, limit, listed.key)
            return
        figure, why = _figure(venue, worked, listed, total)
        asked = Change(
            quantity=figure,
            limit=price,
            time_in_force=tif,
            order_type=order.order_type,
            side=order.side,
            stop=as_decimal(order.stop_price.amount) if order.HasField("stop_price") else None,
            quantity_changed=figure != record.quantity,
        )
        if why := why or venue.not_replaceable(asked):
            if record.quantity not in (None, worked.quantity - listed.before):
                # The book is wrong of what works, whatever was asked for.
                worked.unlike = True
                self._name("differs", worked.placement_id, f"not replaced: {why}")
            await self._not_replaced(venue, worked, why)
            return
        try:
            now, key = await self._ask_once(
                worked.placement_id,
                venue.replace,
                worked.code,
                record,
                worked.venue_order_id,
                asked,
            )
        except VenueRefused as refused:
            book = (worked.quantity - listed.before, held)
            priced = held is None or record.limit in (None, held)
            if record.quantity not in (None, book[0]) or not priced:
                # Refused, it leaves the book wrong of what works: named until
                # a read has the two agree (`_held_to_book`).
                worked.unlike = True
                self._name(
                    "differs",
                    worked.placement_id,
                    f"a replace was refused, and the venue's order is for {record.quantity} at"
                    f" {record.limit} where the book has {book[0]} at {held}: look at both",
                )
            await self._change_refused(
                venue, worked, refused.code, refused.text, refused.raw_key
            )
            return
        except VenueUnanswered:
            worked.replacing = _Replacing(
                request.change_request_id, total, limit, figure, record
            )
            log.info(
                "%s: the replace was not answered; asked about each read", worked.placement_id
            )
            return
        worked.unlisted = (record.quantity, figure)
        await self._replaced(worked, now, total, limit, key)

    async def _not_replaced(self, venue: Venue, worked: Worked, why: str) -> None:
        """A replace rejected `unsupported`, nothing sent: its raw record says
        why, and names the venue account (0.32.0), as a placement's rejection
        does."""
        key = await self._kept(
            venue,
            worked.placement_id,
            {
                "call": "stating what the venue offers",
                "why": why,
                "venue_account_code": worked.code,
            },
        )
        log.info("%s: the replace was rejected unsupported: %s", worked.placement_id, why)
        await self._say(
            placement_id=worked.placement_id,
            event=ops.PLACEMENT_EVENT_REJECTED,
            rejection_reason=ops.REJECTION_REASON_UNSUPPORTED,
            raw_record=self._raw(key),
        )

    async def _replaced(
        self,
        worked: Worked,
        record: VenueOrder | None,
        quantity: Decimal | None,
        limit: ops.Money | None,
        key: str,
        event: int = ops.PLACEMENT_EVENT_REPLACED,
        before: tuple[VenueOrder, str] | None = None,
    ) -> None:
        """A replace the venue took, reported with the quantity and limit now;
        a new order, where the venue gave one, followed from here, the old
        one's fills carried. One the venue made on its own is restated: its
        `quantity` is the new order's, None where the venue states none. The
        old one is read on from `before`, where the venue listed it."""
        if worked.replacing is None and worked.waits:
            # None of this process's: one waiting may be the one taken, sent
            # before a restart. Still open in the book, it is named again.
            self._settled("change", worked.placement_id)
        worked.replacing, worked.replaced = None, True
        self._settled("asked", worked.placement_id)
        now_id = (record.order_id if record is not None else "") or worked.venue_order_id
        if now_id != worked.venue_order_id:
            self.venue_orders.update((worked.venue_order_id, now_id))
            worked._before[worked.venue_order_id] = before
            worked.seen = None
            worked.venue_order_id, worked.unlisted = now_id, None
            # A cancel was of the order replaced: a stop cancels this one.
            worked.cancel_sent = False
            self._count(worked)
        if event == ops.PLACEMENT_EVENT_RESTATED and quantity is not None:
            quantity += self._filled_before(worked)
        worked.quantity = worked.quantity if quantity is None else quantity
        worked.limit = worked.limit if limit is None else as_decimal(limit.amount)
        await self._say(
            placement_id=worked.placement_id,
            event=cast(Any, event),
            venue_order_id=now_id,
            quantity=quantity,
            limit_price=(
                None if limit is None else Money(as_decimal(limit.amount), limit.currency_code)
            ),
            raw_record=self._raw(key),
        )
        await self._under_stop(worked)

    def _filled_before(
        self, worked: Worked, by_id: Mapping[str, VenueOrder] | None = None
    ) -> Decimal:
        """What the orders a placement's order replaced had filled, each as
        the venue lists it now (`by_id`) or last did, else as the book holds
        it. Of a listing a replace is decided on, never less than the book
        holds: it may be behind. A restatement is the venue's own figures: the
        book may still hold a fill the venue took back."""
        filled = Decimal(0)
        for order, seen in worked._before.items():
            listed = (by_id or {}).get(order) or (None if seen is None else seen[0])
            booked = self._held_of(worked, order)[0]
            known = booked if listed is None else listed.filled
            filled += known if by_id is None else max(booked, known)
        return filled

    async def _change_refused(
        self,
        venue: Venue,
        worked: Worked,
        code: str,
        text: str,
        key: str,
        answers: Fact | None = None,
    ) -> None:
        """The venue refused a change: the placement rejected while it works,
        the request ending refused, the venue's code and words as reported.
        Said only of a request the book holds: with none, it is the
        placement's own rejection there."""
        worked.refusals += 1
        await self._say(
            answers=answers,
            placement_id=worked.placement_id,
            event=ops.PLACEMENT_EVENT_REJECTED,
            rejection_reason=ops.REJECTION_REASON_VENUE_REJECTED,
            rejection_as_reported=ops.AsReported(
                scheme=f"{venue.source}:error", code=code, text=text or "the venue refused"
            ),
            raw_record=self._raw(key),
        )

    # ── Reading the venue ───────────────────────────────────────────────

    async def poll(self) -> None:
        """One poll: each fill and bust the book has not answered, sent
        again; the book's placements changed since the last (a backstop for
        a delivery lost); then each account's orders at the venue; and each
        order held to the stops, whatever could not be read."""
        async with self._lock:
            try:
                await self._polled()
            finally:
                await self._cancel_again()
                await self._settle()

    async def _polled(self) -> None:
        self._unread = ""
        await self._send_kept()
        self._patience = _BOOK_SECONDS
        await self._telling.tell_again()
        await self._take_up()
        venue = self._venue()
        if venue is None:
            return
        if self.watermark is not None:
            try:
                await self.catch_up(since=self.watermark)
            except MeridianError as failed:
                # Read again at the next poll: the venue is read, and a
                # stop's cancels sent, all the same.
                self._unread = said(failed)
                log.warning("the book's changes were not read: %s", failed)
        for accepted in list(self._accepted.values()):
            await self._adopt(accepted)
        watched = {w.code for w in self.working.values() if _followed(w)}
        codes = sorted(watched | (self.mapped() & set(await self._reached(venue) or ())))
        for code in codes:
            began = self._now()
            if code in self.mapped() and code not in self.watched.since:
                self._first_read.add(code)
            try:
                orders, key = await self._call(venue.orders, code)
            except (VenueRefused, VenueUnanswered) as failed:
                self._unread = self._unread or str(failed)
                log.warning("%s: the orders were not read: %s", code, failed)
                continue
            await self._read_orders(venue, code, orders, key)
            self._ended_outside(venue, {o.order_id: o for o in orders})
            if code in self._first_read:
                # First watched once read to its end: a read that failed
                # leaves what its orders had filled their history.
                self.watched.first(code, began)
                self._first_read.discard(code)
        for worked in list(self.working.values()):
            if worked.rfq_request and not worked.accepted:
                with self._apart("quotes", worked.placement_id):
                    await self._quotes(venue, worked)
        await self._charges(venue)
        self.shown = Shown(
            working=sum(1 for w in self.working.values() if not w.ended),
            held=len(self.held),
            unknown=sum(1 for w in self.working.values() if w.unknown or w.unanswered),
            last_poll=self._now(),
        )
        self._show_error()

    @contextlib.contextmanager
    def _apart(self, kind: str, pid: str) -> Iterator[None]:
        """One placement's trouble its own: named, and read again next."""
        try:
            yield
        except MeridianError as failed:
            self._name(kind, pid, f"read again at the next poll: {said(failed)}")

    # What fails is named on the Connections page until it is settled.

    def _name(self, kind: str, named: str, why: str) -> None:
        words = f"{named}: {why}" if named else why
        if self._unseen.get((kind, named)) != words:
            log.warning("%s", words)
        self._unseen[kind, named] = words

    def _settled(self, kind: str, named: str = "") -> None:
        self._unseen.pop((kind, named), None)

    def _said_unseen(self) -> str:
        """Each thing not sent, dropped or refused, the first few in words
        and the others counted."""
        told = (self._telling.dropped, self._telling.why)
        every = [
            *self._unbooked.values(),
            *(f"{pid}: {why}" for each in told for pid, why in each.items()),
            *self._unseen.values(),
        ]
        more = len(every) - NAMED_MOST
        return "; ".join(every[:NAMED_MOST]) + (f" (and {more} more)" if more > 0 else "")

    def _show_error(self) -> None:
        whys = (self._unsafe or self._unread, self._said_unseen())
        self.shown.error = "; ".join(filter(None, whys))

    async def _read_orders(
        self, venue: Venue, code: str, orders: list[VenueOrder], key: str
    ) -> None:
        """An account's orders as the venue answered them: each placement's
        order reported as it stands now."""
        self._averages_to = max(self._averages_to, places_of(o.average for o in orders))
        by_id = {o.order_id: o for o in orders}
        mine = [w for w in self.working.values() if w.code == code]
        answered = resolve_unanswered(
            [w.placement_id for w in mine if w.unanswered], orders, lambda o: o.client_order_id
        )
        for worked in mine:
            if _followed(worked):
                with self._apart("read", worked.placement_id):
                    self._settled("read", worked.placement_id)
                    await self._read_order(
                        venue, worked, answered.get(worked.placement_id), by_id, key
                    )
        if code not in self.mapped():
            return
        # While a placement on the account is unanswered and its outcome
        # unknown is still to be said, only an order that could be its --
        # one naming it, or naming no client order ID -- is held back from
        # the venue-originated ones. Once it is said unknown the hold ends: the
        # trader resolves it, and the venue's own orders are reported.
        unanswered = any(w.unanswered and w.unreported for w in mine)
        placed = {w.venue_order_id for w in self.working.values()} | self.venue_orders
        placed.discard("")
        while after := {o.order_id for o in orders if o.replaces in placed} - placed:
            # What replaced a placement's order, however many times over.
            placed |= after
        unlisted = [
            (each, read)
            for oid, (at, each, read) in self._owed.items()
            if at == code and oid not in by_id
        ]
        for record, read in [*((o, key) for o in orders), *unlisted]:
            if record.order_id in placed:
                continue
            if unanswered and not record.client_order_id:
                continue
            if record.client_order_id and (
                record.client_order_id in self.working or record.client_order_id in self.held
            ):
                continue
            why = await self._alone(self._originated(venue, code, record, read))
            self._owed.pop(record.order_id, None)
            if not self._booked_whole(record.order_id, code, why):
                self._owed[record.order_id] = (code, record, read)

    def _ended_outside(self, venue: Venue, by_id: dict[str, VenueOrder]) -> None:
        """Whether each watched order listed is ended, kept as it changes."""
        changed = False
        for oid, held in self.watched.orders.items():
            if oid in by_id:
                over = venue.statuses.get(by_id[oid].status) in ENDING
                changed, held.over = changed or over != held.over, over
        if changed:
            self.watched.save()

    async def _read_order(
        self,
        venue: Venue,
        worked: Worked,
        found: VenueOrder | None,
        by_id: dict[str, VenueOrder],
        key: str,
    ) -> None:
        """A placement's order as the venue lists it, `found` where it was
        looked for by its client order ID."""
        if worked.unanswered:
            if found is None:
                if worked.unreported:
                    await self._say_unknown(worked, key)
                return
            await self._found(worked, found, key)
        record, read = by_id.get(worked.venue_order_id), key
        listed = record is not None
        if record is None and worked.ending is not None:
            # Listed no more, its end or a fill taken back not in the book
            # yet: gone on from as it was last read.
            record, read = worked.ending
        if record is None or record.order_id != worked.venue_order_id:
            return
        ended = bool(worked.ended)
        if worked.rfq_request and worked.accepted and not worked.quotes_said:
            await self._quote_outcomes(worked, key)
        await self._report_status(venue, worked, record, read, by_id)
        if worked.unlike and not worked.adopted:
            self._held_to_book(venue, worked, by_id)
        # Shown so by this answer: in a status that is mapped, and not one
        # behind what was read before.
        shown = venue.statuses.get(record.status) in (WORKING, SUSPENDED, DONE_FOR_DAY)
        behind = record.updated_at and worked.seen and record.updated_at < worked.seen
        if listed and worked.cancel_sent and not worked.ended and shown and not behind:
            worked.cancel_polls += 1
            if worked.cancel_polls >= CANCEL_POLLS:
                waited = f"{CANCEL_POLLS * self._every():g} seconds"
                why = f"its order still works {waited} after the venue took its cancel"
                self._name("cancel", worked.placement_id, f"{why}; not asked again")
        whole = not worked.pending and worked.placement_id not in self._unbooked
        if ended and listed and whole:
            # Looked at for a bust: read, and the book held to it.
            worked.ended_polls += 1

    async def _say_unknown(self, worked: Worked, key: str) -> None:
        """A placement noted as sent, by another pod or an earlier process,
        and not among the venue's orders: said outcome unknown once, through
        the sidecar (a deposed pod's report is fenced), and still looked for
        by its client order ID."""
        if worked.placement_id in self._telling.waiting:
            return
        worked.said_unknown = True
        if _said_unknown(worked.placement_id) in self._sent:
            worked.unreported = False
        else:
            await self._say(
                placement_id=worked.placement_id,
                event=ops.PLACEMENT_EVENT_OUTCOME_UNKNOWN,
                unknown_reason=ops.UNKNOWN_REASON_REQUEST_UNANSWERED,
                raw_record=self._raw(key),
            )

    async def _found(self, worked: Worked, record: VenueOrder, key: str) -> None:
        """An unanswered placement's order, found by its client order ID: an
        RFQ's quote outcomes, its status, and its outcome said resolved
        where it was said unknown, follow (`_read_orders`)."""
        worked.venue_order_id = record.order_id
        worked.unanswered = False
        worked.unreported = False
        self._settled("asked", worked.placement_id)

    async def _originated(self, venue: Venue, code: str, record: VenueOrder, key: str) -> str:
        """A venue order no placement names (contract v23): each fill after
        the plugin first watched the account reported on no placement. Why
        the book does not hold one sent; "" for none."""
        held = self.watched.orders.get(record.order_id)
        if held is None and record.filled and code in self._first_read:
            # What it had filled when the plugin first read the account is
            # the account's history, never reported; only what it fills
            # after is (0.31.0, as SnapTrade read it).
            return self._its_history(venue, code, record)
        if held is None:
            if not record.filled:
                return ""
            since = self.watched.since.get(code)
            last = record.filled_at or record.updated_at or record.placed_at
            if since is None or (last is not None and last < since):
                return self._its_history(venue, code, record)
            held = Originated(
                venue_order_id=record.order_id,
                code=code,
                client_order_id=record.client_order_id,
                symbol=record.symbol,
                side=venue.sides_said.get(record.side, 0),
            )
            self.watched.orders[record.order_id] = held
            self.watched.save()
        if held.adopted:
            return ""
        if self._waits(held.venue_order_id):
            # Sent again at the start of each poll: nothing more is derived
            # for the order until the book answers it.
            return self._unbooked.get(held.venue_order_id, "")
        if any(p.venue_order_id == held.venue_order_id for p in self._accepted.values()):
            # An accept's placement is to be taken up first.
            return self._unbooked.get(held.venue_order_id, "")
        if held.sent is not None and not await self._sent_in_book(held):
            return _UNSHOWN
        if record.filled < held.filled and (
            why := await self._originated_busts(held, record.filled, key)
        ):
            return why
        average = average_of(record.filled, record.average)
        if record.filled <= held.filled:
            if held.filled and record.filled == held.filled and average is not None:
                held.average = average
            return ""
        at = record.filled_at or record.updated_at or self._now()
        if not held.instrument_id and not await self._originated_instrument(
            venue, held, at, record
        ):
            return "its instrument is not held"
        if not held.side:
            log.warning(
                "%s: the venue's side %r names none of the contract's: not reported",
                held.venue_order_id,
                record.side,
            )
            return f"the venue's side {record.side!r} is not known"
        grown = record.filled - held.filled
        kind = ops.EXECUTION_KIND_VENUE_REPORTED
        if record.last_fill is not None and record.last_fill[0] == grown:
            price = said = record.last_fill[1]
        elif average is not None:
            price, _ = inferred(
                held.filled,
                record.filled,
                average,
                stood=held.average,
                paid=held._paid,
                averages_to=self._averages_to,
                places=self.price_places,
            )
            said = average
            kind = ops.EXECUTION_KIND_INFERRED
        else:
            return "the venue states no price for a fill"
        derived = fill_id(
            held.venue_order_id, len(held.executions), _ns_or_0(record.updated_at), said, grown
        )
        if derived is None:
            log.warning(
                "%s: a fill of %s derives no ID (%s at %s): not reported",
                held.venue_order_id,
                grown,
                said,
                record.updated_at,
            )
            return "a fill derives no ID"
        traded = self._trade_date(at, record.market_zone)
        settles = await self.compute_date(
            settlement=ops.SettlementDateInputs(
                instrument_id=held.instrument_id, trade_date=traded.isoformat()
            ),
            as_of_ns=_ns(at),
        )
        computed = settles.outcome == ops.DATE_OUTCOME_COMPUTED and bool(settles.date)
        stated = "" if computed else await self._stated(venue, code, record, traded)
        if not computed and not stated:
            return "a fill has no settlement date yet"
        kept = self._unplaced_asked[derived] = Kept(
            dict(
                venue_account_code=code,
                instrument_id=held.instrument_id,
                side=cast(Any, held.side),
                venue_order_id=held.venue_order_id,
                venue_client_order_id=held.client_order_id,
                venue_execution_id=derived,
                kind=kind,
                source=ops.EXECUTION_SOURCE_PRIMARY,
                quantity=grown,
                price=Money(price, held.currency or self.default_currency),
                trade_time_ns=_ns(at),
                trade_date=traded.isoformat(),
                finality=Finality(level=ops.FINALITY_LEVEL_FINAL, at_ns=_ns(at)),
                settlement_date=stated,
                computed_settlement_date=settles.date if computed else "",
                settlement_date_basis=basis_of(settles.basis) if computed else None,
                raw_record=self._raw(key),
                idempotency_key=fact_key(ops.FINALITY_LEVEL_FINAL, derived),
                execution_id_source=ops.EXECUTION_ID_SOURCE_DERIVED,
            ),
            record.filled,
            average,
        )
        # Kept before it is sent: should its reply be lost, or the process
        # stop before the answer is kept, the book is read for it first.
        held.sent = (derived, record.filled, traded.isoformat())
        self.watched.save()
        why = await self._unplaced_reported(held, derived, kept)
        if not why:
            log.info(
                "%s: a fill of %s on no placement (%s), placed outside the platform",
                code,
                grown,
                held.venue_order_id,
            )
        return why

    def _its_history(self, venue: Venue, code: str, record: VenueOrder) -> str:
        """An order's fills before the plugin watched its account, counted
        on from and never reported."""
        self.history.add(record.order_id)
        log.info(
            "%s: the venue lists an order no placement names (%s), filled before this "
            "plugin watched the account: its history, not reported",
            code,
            record.order_id,
        )
        self.watched.orders[record.order_id] = Originated(
            venue_order_id=record.order_id,
            code=code,
            client_order_id=record.client_order_id,
            symbol=record.symbol,
            side=venue.sides_said.get(record.side, 0),
            filled=record.filled,
            average=average_of(record.filled, record.average),
        )
        self.watched.save()
        return ""

    def _waits(self, venue_order_id: str) -> bool:
        """Whether a fill or bust sent on no placement for a venue order is
        not answered yet."""
        return any(
            kept.asked["venue_order_id"] == venue_order_id
            for kept in self._unplaced_asked.values()
        )

    async def _unplaced_reported(self, held: Originated, fact: str, kept: Kept) -> str:
        """A fill or bust on no placement sent, and counted once the book
        holds it: "" then, else why not. A fill whose key the book holds
        under another request is held as sent, read for in the book at the
        next read; one it refused otherwise is forgotten."""
        why, done = await self._told(held.venue_order_id, fact, kept)
        if why:
            return why
        self._unplaced_asked.pop(fact, None)
        if isinstance(done, CommandRefused):
            if not _conflict(done):
                if kept.busts is None:
                    held.sent = None
                    self.watched.save()
                return f"the book refused it: {said(done)}"
            if kept.busts is None:
                self._conflicted.add(fact)
                return _UNSHOWN
        else:
            held.executions[fact] = _recorded(done)
        if kept.busts is not None:
            # Its key held under another request too: the book holds the bust.
            held.fills.remove(kept.busts)
            held.terms.pop(kept.busts[0], None)
            held.filled, held.average, held._paid = kept.filled, kept.average, None
        else:
            held.sent = None
            held.fills.append((fact, kept.filled, str(kept.asked["trade_date"])))
            before = held._paid
            if before is None:
                before = _paid([(held.filled, held.average)]) if held.filled else Decimal(0)
            quantity, price = kept.asked["quantity"], kept.asked["price"].amount
            now = quantity * price
            held.terms[fact] = (quantity, price)
            held._paid = None if before is None else before + now
            held.filled, held.average = kept.filled, kept.average
            held.charge_polls = 0
        self.watched.save()
        return ""

    async def _originated_instrument(
        self, venue: Venue, held: Originated, at: datetime, order: VenueOrder | None = None
    ) -> bool:
        """The record a venue-originated order names, by every identifier
        the venue states -- its FIGI and the rest beside its symbol -- and
        the currency it states (0.32.0; SnapTrade's, restored in its own
        code at 0.31.0), each fill priced in that currency, else the
        record's; reported missing, once, where they name none."""
        stated = list(order.identifiers) if order is not None else []
        identifiers = [*stated]
        if held.symbol:
            identifiers.append(
                ops.Identifier(scheme="symbol", value=held.symbol, source=venue.source)
            )
        if not identifiers:
            return False
        currency = order.currency if order is not None else ""
        found = await self.resolve_identifier(
            identifiers=identifiers, as_of_ns=_ns(at), stated_currency=currency
        )
        if not (found.found and found.instrument_id):
            if not held.missing:
                held.missing = True
                await self.report_missing_instrument(
                    source=venue.source,
                    identifiers=identifiers,
                    as_of_ns=_ns(at),
                    reason=found.miss_reason or ops.MISS_REASON_NOT_FOUND,
                    observed_at_ns=_ns(self._now()),
                )
            return False
        held.instrument_id = str(found.instrument_id)
        if currency:
            held.currency = currency
            return True
        record = await self.resolve_instrument(instrument_id=held.instrument_id)
        held.currency = (
            record.instrument.currency if record.found else ""
        ) or self.default_currency
        return True

    async def _sent_in_book(self, held: Originated) -> bool:
        """A fill on no placement sent and not answered, read for in the
        book: held as reported where the book holds it; else forgotten, and
        derived again from what the venue states. False where the book said
        it holds it, and this read does not show it."""
        assert held.sent is not None
        sent, cumulative, traded = held.sent
        recorded: ops.Execution | None = None
        async for listed in self._book():
            # An accepted fill's order carries it, whatever page it is on.
            carried = (e for order in listed.orders for e in order.executions)
            for execution in (*listed.executions, *carried):
                if (
                    execution.venue_execution_id == sent
                    and execution.venue_order_id == held.venue_order_id
                ):
                    recorded = execution
        if recorded is not None:
            held.executions[sent] = str(recorded.execution_id)
            price = _price_of(recorded)
            if price is not None:
                held.terms[sent] = (as_decimal(recorded.quantity), price)
            held.fills.append((sent, cumulative, traded))
            before = _paid([(held.filled, held.average)]) if held.filled else Decimal(0)
            paid = _paid([(as_decimal(recorded.quantity), _price_of(recorded))])
            known = before is not None and paid is not None
            held.average = (before + paid) / cumulative if known else None  # type: ignore[operator]
            held._paid = None
            held.filled = cumulative
        elif sent in self._conflicted:
            return False
        self._conflicted.discard(sent)
        held.sent = None
        self.watched.save()
        return True

    async def _originated_busts(self, held: Originated, filled: Decimal, key: str) -> str:
        """Each fill on no placement beyond what the venue now states filled,
        busted: closed in the book with nothing to answer (ruling 18). Why
        the book does not hold one; "" where it holds each."""
        fills = sorted(held.fills, key=lambda f: f[1])
        if not fills:
            return ""
        terms: dict[str, tuple[Decimal, Decimal | None]] = {**held.terms}
        if any(fact not in terms for fact, _, _ in fills):
            # Reported by an SDK that kept none.
            async for listed in self._book():
                for each in listed.executions:
                    if each.venue_order_id == held.venue_order_id:
                        known_as = (as_decimal(each.quantity), _price_of(each))
                        terms.setdefault(each.venue_execution_id, known_as)
        if any(fact not in terms for fact, _, _ in fills):
            return "a fill to take back is not in the book's read yet"
        # What it had filled, and been paid, before its first fill reported.
        stands = [terms[f] for f, _, _ in fills]
        first = fills[0][1] - stands[0][0]
        paid = _paid(stands)
        if paid is not None and held.average is not None:
            paid = held.average * held.filled - paid
        else:
            paid = None
        while fills and fills[-1][1] > filled:
            entry = fills.pop()
            stands.pop()
            fill, _, traded = entry
            busted = held.executions[fill]
            left, rest = fills[-1][1] if fills else first, _paid(stands)
            known = left and paid is not None and rest is not None
            kept = self._unplaced_asked[bust_id(fill)] = Kept(
                dict(
                    venue_account_code=held.code,
                    instrument_id=held.instrument_id,
                    side=cast(Any, held.side),
                    venue_order_id=held.venue_order_id,
                    venue_execution_id=bust_id(fill),
                    kind=ops.EXECUTION_KIND_VENUE_REPORTED,
                    source=ops.EXECUTION_SOURCE_PRIMARY,
                    quantity=Decimal(0),
                    price=Money(
                        round(held.average or Decimal(0), self.price_places),
                        held.currency or self.default_currency,
                    ),
                    trade_date=traded,
                    supersedes=busted,
                    raw_record=self._raw(key),
                    idempotency_key=fact_key(None, bust_id(fill)),
                    execution_id_source=ops.EXECUTION_ID_SOURCE_DERIVED,
                ),
                left,
                (paid + rest) / left if known else None,  # type: ignore[operator]
                busts=entry,
            )
            if why := await self._unplaced_reported(held, bust_id(fill), kept):
                return why
        return ""

    async def on_update(
        self, event: str, record: VenueOrder, fill: Fill | None, key: str
    ) -> None:
        """One of the venue's trade updates, where it streams them: the order as it
        stands, and the fill as the venue stated it, where it is one."""
        async with self._lock:
            venue = self._venue()
            if venue is None:
                return
            worked = next(
                (
                    w
                    for w in self.working.values()
                    if w.venue_order_id == record.order_id
                    or (not w.venue_order_id and w.placement_id == record.client_order_id)
                    or (
                        w.venue_order_id
                        and w.venue_order_id == record.replaces
                        and w.replacing is not None
                    )
                ),
                None,
            )
            if worked is None:
                return
            if worked.unanswered and not worked.venue_order_id:
                await self._found(worked, record, key)
            said_so = (venue, worked, event, record.reason or event, key)
            if event == "order_replace_rejected":
                if worked.replacing is not None:
                    worked.replacing = None
                    self._settled("asked", worked.placement_id)
                    await self._change_refused(*said_so)
                return
            if event == "order_cancel_rejected":
                # Each cancel asked for ends refused; one not told the book
                # yet is not told.
                worked.cancel_sent, worked.refused_first = False, bool(worked.cancelling)
                asked, worked.cancel_asked = worked.cancel_asked, False
                stopped, worked.stopped = worked.stopped, None
                if stopped is not None:
                    await self._change_refused(*said_so, answers=stopped)
                if asked:
                    await self._change_refused(*said_so)
                return
            if (
                worked.replacing is not None
                and record.order_id != worked.venue_order_id
                and record.replaces == worked.venue_order_id
            ):
                asked_for = worked.replacing
                await self._replaced(worked, record, asked_for.total, asked_for.limit, key)
            await self._report_status(venue, worked, record, key, None, fill)
            await self._settle()

    def _held_to_book(
        self, venue: Venue, worked: Worked, by_id: Mapping[str, VenueOrder]
    ) -> None:
        """The order of a placement worked again, held to the book's figures
        from the first read on, until one agrees: a process before this one
        may have had a replace taken, its reply lost, and the book show no
        more of it than a request open or refused."""
        record, pid = by_id.get(worked.venue_order_id), worked.placement_id
        if worked.ended:
            worked.unlike = False
        works = record is not None and venue.statuses.get(record.status) == WORKING
        if record is None or not works or worked.replacing is not None:
            return
        total = record.quantity and record.quantity + self._filled_before(worked)
        if total in (None, worked.quantity) and (
            None in (record.limit, worked.limit) or record.limit == worked.limit
        ):
            worked.unlike = False
            self._settled("differs", pid)
            return
        why = f"the venue's order comes to {total} at {record.limit}, and the book's placement"
        why = f"{why} is for {worked.quantity} at {worked.limit}: look at both"
        self._name("differs", pid, why)

    async def _report_status(
        self,
        venue: Venue,
        worked: Worked,
        record: VenueOrder,
        key: str,
        by_id: dict[str, VenueOrder] | None = None,
        fill: Fill | None = None,
    ) -> None:
        """What the venue's record of the order says now, as facts."""
        if record.order_id == worked.venue_order_id and record.updated_at is not None:
            if worked.seen is not None and record.updated_at < worked.seen:
                return
            worked.seen = record.updated_at
            if by_id is not None and not _behind(worked, record):
                worked.unlisted = None
        ends = venue.statuses.get(record.status) in ENDING
        last, worked.ending = worked.ending, (record, key) if ends else None
        full = last is not None and venue.statuses.get(last[0].status) == FILLED
        if not ends and (full or worked.ended == "filled"):
            # A fill taken back after it filled, in the book by then or not:
            # it works again, and a cancel taken before is asked for again.
            worked.ended, worked.ended_polls, worked.cancel_sent = "", 0, False
            self._settled("short", worked.placement_id)
        if worked.adopted:
            # The accept's placement, created at filled: its order's later
            # fills and busts alone (contract v23).
            whole = await self._fills(venue, worked, record, key, fill, by_id)
            if whole and ends:
                worked.ended = worked.ended or "filled"
            return
        category = venue.statuses.get(record.status)
        if category is None:
            if worked.unknown != record.status:
                worked.unknown = record.status
                await report_status_not_mapped(
                    _Saying(self), worked.placement_id, record.status, venue.source, key
                )
                worked.said_unknown = True
            return
        if worked.said_unknown:
            # Its outcome found by asking the venue (W11.10): said resolved,
            # so the book drops its condition, before what the venue says.
            await self._say(
                placement_id=worked.placement_id,
                event=ops.PLACEMENT_EVENT_OUTCOME_RESOLVED,
                raw_record=self._raw(key),
            )
            worked.said_unknown = False
        # A rejection is an end as any other, told after the fills; one of an
        # order that filled nothing says no acknowledgement before it.
        never = category == REJECTED and not record.filled
        if not never and (not worked.acknowledged or worked.unknown):
            worked.acknowledged = True
            worked.unknown = ""
            if worked.venue_order_id:
                self.venue_orders.add(worked.venue_order_id)
            await self._say(
                placement_id=worked.placement_id,
                event=ops.PLACEMENT_EVENT_ACKNOWLEDGED,
                venue_order_id=worked.venue_order_id,
                routed_at_ns=_ns(record.placed_at or self._now()),
                routed_precision=ops.TIME_PRECISION_MICROSECOND,
                raw_record=self._raw(key),
            )
        if category == REPLACED and record.replaced_by and by_id is not None:
            successor, old = by_id.get(record.replaced_by), (record, key)
            await self._fills(venue, worked, record, key, None, by_id)
            if successor is not None:
                # Followed, and cancelled under a stop, whether or not the book
                # holds the old one's fills: they are read on (`_before`).
                if (asked := worked.replacing) is not None:
                    await self._replaced(
                        worked, successor, asked.total, asked.limit, key, before=old
                    )
                else:
                    # The venue replaced it on its own (a corporate action,
                    # say): restated, and its new order followed.
                    await self._replaced(
                        worked,
                        successor,
                        successor.quantity,
                        None,
                        key,
                        event=ops.PLACEMENT_EVENT_RESTATED,
                        before=old,
                    )
                await self._report_status(venue, worked, successor, key, by_id)
            return
        if worked.replacing is not None and category in (WORKING, FILLED):
            # A replace the venue never answered, shown taken in place, by an
            # order that has filled since too.
            # The order shows the quantity the venue was sent; the book is
            # told the placement's.
            asked = worked.replacing
            if asked.shown_by(record):
                if by_id is None:
                    # Streamed: a listing may be behind it still.
                    worked.unlisted = (asked.listed.quantity, record.quantity)
                await self._replaced(worked, record, asked.total, asked.limit, key)
            elif ("asked", worked.placement_id) not in self._unseen:
                why = "is not answered, and the venue's order does not show it"
                self._name("asked", worked.placement_id, f"the replace {asked.request} {why}")
        whole = await self._fills(venue, worked, record, key, fill, by_id)
        stands = category if category in (SUSPENDED, DONE_FOR_DAY) else ""
        standing, worked.standing = worked.standing, stands
        if category in ENDING and (not whole or (worked._before and by_id is None)):
            # Not ended while the venue states more filled than the book
            # holds, a fill or bust sent is not answered, or the orders it
            # replaced are not read with it: read again.
            return
        if category == REJECTED and worked.ended in ("", "filled"):
            await self._rejected(venue, worked, record, key)
        elif category in (CANCELLED, EXPIRED) and worked.ended in ("", "filled"):
            worked.ended = ENDING[category]
            await self._say(
                ends=True,
                placement_id=worked.placement_id,
                event=(
                    ops.PLACEMENT_EVENT_CANCELLED
                    if category == CANCELLED
                    else ops.PLACEMENT_EVENT_EXPIRED
                ),
                raw_record=self._raw(key),
            )
        elif category == SUSPENDED != standing:
            await self._say(
                placement_id=worked.placement_id,
                event=ops.PLACEMENT_EVENT_SUSPENDED,
                raw_record=self._raw(key),
            )
        elif category == DONE_FOR_DAY != standing:
            await self._say(
                placement_id=worked.placement_id,
                event=ops.PLACEMENT_EVENT_DONE_FOR_DAY,
                raw_record=self._raw(key),
            )
        elif category == FILLED:
            worked.ended = "filled"
            if whole and worked.filled < worked.quantity:
                # A reduction the venue took and no process told, say: the
                # rest stays committed in the book, and nothing works it.
                why = f"the venue's order is filled at {worked.filled}, and the book's"
                why = f"{why} placement is for {worked.quantity}: look at both"
                self._name("short", worked.placement_id, why)
            else:
                self._settled("short", worked.placement_id)
        if worked.ended:
            for settled in ("asked", "change", "early", "superseded", "unsent", "differs"):
                self._settled(settled, worked.placement_id)

    async def _rejected(
        self, venue: Venue, worked: Worked, record: VenueOrder, key: str
    ) -> None:
        """An order the venue rejected after taking it, reported as it says."""
        worked.ended = "rejected"
        await self._say(
            ends=True,
            placement_id=worked.placement_id,
            event=ops.PLACEMENT_EVENT_REJECTED,
            rejection_reason=ops.REJECTION_REASON_VENUE_REJECTED,
            rejection_as_reported=ops.AsReported(
                scheme=f"{venue.source}:order-status",
                code=record.status,
                text=record.reason or record.status,
            ),
            raw_record=self._raw(key),
        )

    # ── What the book has not answered ──────────────────────────────────

    async def _act(self, act: str, asked: dict[str, Any]) -> Any:
        token = READ_DEADLINE.set(self._patience)
        try:
            return await getattr(self, act)(**asked)
        except Exception as failed:
            self._hurry(failed)
            raise
        finally:
            READ_DEADLINE.reset(token)

    async def _say(
        self, *, answers: Fact | None = None, ends: bool = False, **asked: Any
    ) -> None:
        """An event the venue made on a placement, told the book in its turn,
        and whether it ends the placement; nothing is raised. An unknown
        outcome is noted said once the book has answered it, so a new process
        says it where the book never did."""
        pid = str(asked["placement_id"])
        fact = self._telling.place(pid)
        fact.act, fact.answers, fact.ends = "report_placement", answers, ends
        if asked.get("unknown_reason") == ops.UNKNOWN_REASON_REQUEST_UNANSWERED:
            fact.then = lambda: self._note_unknown(pid)
        fact.asked = {**asked, "idempotency_key": act_key()}
        await self._telling.tell(pid)

    def _note_unknown(self, pid: str) -> None:
        try:
            self._sent.note(_said_unknown(pid))
        except OSError as failed:
            # The book's condition says it on a restart all the same.
            log.warning("%s: its outcome unknown report was not noted: %s", pid, failed)
        if pid in self.working:
            self.working[pid].unreported = False

    async def _send_kept(self) -> None:
        """Each fill and bust the book has not answered, sent again as it
        was, from the request alone, whatever the venue now lists: all
        together and each given `_BOOK_SECONDS`, so one it does not answer
        holds back no other."""

        async def placed(worked: Worked, fact: str, kept: Kept) -> None:
            self._booked_whole(
                worked.placement_id, worked.code, await self._reported(worked, fact, kept)
            )

        async def unplaced(held: Originated, fact: str, kept: Kept) -> None:
            why = await self._unplaced_reported(held, fact, kept)
            self._booked_whole(held.venue_order_id, held.code, why)

        sends: list[Awaitable[None]] = [
            placed(worked, fact, kept)
            for worked in self.working.values()
            for fact, kept in worked.pending.items()
        ]
        for fact, kept in list(self._unplaced_asked.items()):
            held = self.watched.orders.get(str(kept.asked["venue_order_id"]))
            if held is not None and held.adopted:
                continue
            if held is None or not (
                kept.busts in held.fills if kept.busts else held.sent and held.sent[0] == fact
            ):
                # Settled by another pod, its order read from storage since.
                del self._unplaced_asked[fact]
                self._unbooked.pop(str(kept.asked["venue_order_id"]), None)
                continue
            sends.append(unplaced(held, fact, kept))
        token = READ_DEADLINE.set(_BOOK_SECONDS)
        try:
            for raised in await asyncio.gather(*sends, return_exceptions=True):
                if isinstance(raised, BaseException):
                    raise raised
        finally:
            READ_DEADLINE.reset(token)

    async def _told(self, named: str, fact: str, kept: Kept) -> tuple[str, Any]:
        """A fill or bust sent, as the same request however often, until the
        book answers it (M8 section 9 item 6): "" and its answer, or the
        refusal that settles it (`_SETTLING`). Else why it is not settled:
        whatever the failure, an earlier send may be recorded, so the
        request is kept and its order waits; nothing is raised."""
        try:
            done = await self.report_execution(**kept.asked)
        except Exception as failed:
            if isinstance(failed, CommandRefused) and failed.reason in _SETTLING:
                log.warning(
                    "%s: the book will not record %s (%s); read again before the next",
                    named,
                    fact,
                    failed,
                )
                return "", failed
            self._hurry(failed)
            log.warning("%s: %s is not answered (%s); sent again", named, fact, said(failed))
            return f"not answered: {said(failed)}", None
        if not done.HasField("execution"):
            # Kept by the book for a person, on no account it could place it
            # in: not in the book as this order's fill until it says so.
            log.warning("%s: the book keeps %s unplaced; sent again", named, fact)
            return "the book keeps it unplaced, in no account", None
        return "", done

    def _hurry(self, failed: Exception) -> None:
        """A call given no answer shortens those after it in this poll; one
        refused was answered."""
        if isinstance(failed, CallFailed) and failed.kind in ("timeout", "no handler"):
            self._patience = _HURRIED_SECONDS

    async def _alone(self, work: Awaitable[str]) -> str:
        """An order's fills worked, each call given what the book is given
        (`_BOOK_SECONDS`): why the book does not hold them all, "" where it
        does. A call that fails is its order's alone, asked again at the
        next read, so nothing is raised."""
        token = READ_DEADLINE.set(self._patience)
        try:
            return await work
        except Exception as failed:
            self._hurry(failed)
            return said(failed)
        finally:
            READ_DEADLINE.reset(token)

    def _booked_whole(self, named: str, account: str, why: str) -> bool:
        """Whether the book holds all the venue states filled on an order;
        where it does not, why, said on the Connections page by the
        placement (or the venue order on none) and its account."""
        if not why:
            self._unbooked.pop(named, None)
            return True
        if why == self._unbooked.get(named):
            return False
        said = f"{named} in {account}: its fills are not all in the book: {why}"
        if self._unbooked.get(named) != said:
            log.warning("%s", said)
        self._unbooked[named] = said
        self._show_error()
        return False

    async def _fills(
        self,
        venue: Venue,
        worked: Worked,
        record: VenueOrder,
        key: str,
        fill: Fill | None,
        by_id: dict[str, VenueOrder] | None,
    ) -> bool:
        """An order's fills reported as the venue now states them, those of
        the orders it replaced first: whether the book holds them all. One
        waiting for an answer has nothing more derived, its request sent
        again at the start of the next poll."""
        whys: list[str] = []
        older = None if worked.adopted or not by_id else by_id.get(record.replaces)
        while older is not None and older.order_id not in worked._before:
            # One the book does not name: it refused its replacement for good,
            # and a process before this one followed the next.
            worked._before[older.order_id] = None
            older = by_id.get(older.replaces) if by_id else None
        for before, seen in list(worked._before.items()):
            listed = (by_id or {}).get(before)
            seen = worked._before[before] = seen if listed is None else (listed, key)
            if seen is not None and not worked.pending:
                whys.append(await self._alone(self._derived(venue, worked, *seen, None)))
        if worked.pending:
            return False if not whys else self._booked_whole(
                worked.placement_id, worked.code, next(filter(None, whys), "not answered")
            )  # fmt: skip
        whys.append(await self._alone(self._derived(venue, worked, record, key, fill)))
        return self._booked_whole(
            worked.placement_id, worked.code, next(filter(None, whys), "")
        )

    async def _derived(
        self, venue: Venue, worked: Worked, record: VenueOrder, key: str, fill: Fill | None
    ) -> str:
        """A fill from an order's filled quantity growing, counted on from
        what the book holds of that venue order; as the venue stated it
        where it did, else inferred from what was paid. Why the book does
        not hold what the venue states; "" where it does."""
        own, order = record.filled, record.order_id or worked.venue_order_id
        filled, _ = self._held_of(worked, order)
        if own != filled or worked._unshown:
            # Read from the book just before deriving: what it holds filled
            # and how many fills, never what this process last sent (M8
            # section 9 item 3).
            self._read_back(worked, await self._book_holds(worked))
            if worked._unshown and worked._unshown not in worked.executions:
                return _UNSHOWN
            worked._unshown = ""
            filled, _ = self._held_of(worked, order)
        if own < filled and (why := await self._busts(worked, order, own, key)):
            return why
        filled, paid = self._held_of(worked, order)
        average = average_of(own, record.average)
        self._averages_to = max(self._averages_to, places_of([average]))
        if own <= filled:
            if average is not None:
                worked._averages[order] = (own, average)
            return ""
        grown = own - filled
        kind = ops.EXECUTION_KIND_VENUE_REPORTED
        at = record.filled_at or record.updated_at
        last = record.last_fill is not None and record.last_fill[0] == grown
        if fill is not None and fill.quantity == grown:
            price, at = fill.price, fill.at or at
        elif record.last_fill is not None and last:
            price = record.last_fill[1]
        elif average is not None:
            at_filled, stood = worked._averages.get(order, (filled, None))
            price, rounded = inferred(
                filled,
                own,
                average,
                stood=stood if at_filled == filled else None,
                paid=paid,
                averages_to=self._averages_to,
                places=self.price_places,
            )
            kind = ops.EXECUTION_KIND_INFERRED
            if rounded:
                log.info(
                    "%s: a fill's price rounded to %s places: %s",
                    worked.placement_id,
                    self.price_places,
                    price,
                )
        else:
            return "the venue states no price for a fill"
        at = at or self._now()
        traded = self._trade_date(at, record.market_zone)
        await _symbol_filled(self, venue.source, worked, record.symbol, _ns(at))
        settles = await self.compute_date(
            settlement=ops.SettlementDateInputs(
                instrument_id=worked.instrument_id, trade_date=traded.isoformat()
            ),
            as_of_ns=_ns(at),
        )
        computed = settles.outcome == ops.DATE_OUTCOME_COMPUTED and bool(settles.date)
        stated = "" if computed else await self._stated(venue, worked.code, record, traded)
        if not computed and not stated:
            # Never sent with a guessed date: asked again on the next read.
            if not worked.waiting:
                worked.waiting = True
                log.info(
                    "%s: no settlement date yet (%s); asked again each read",
                    worked.placement_id,
                    ops.DateOutcome.Name(settles.outcome),
                )
            return "a fill has no settlement date yet"
        worked.waiting = False
        if self.latency is not None and kind == ops.EXECUTION_KIND_VENUE_REPORTED:
            self.latency.fill_delay(self.session, self._clock_ns() - _ns(at))
        # The price the ID is derived from is the order's as the venue
        # states it, the same on its stream and on a read of its orders:
        # the last fill's where stated, else the average.
        said = (
            record.last_fill[1]
            if record.last_fill is not None and last
            else average
            if average is not None
            else price
        )
        derived = fill_id(
            order,
            worked.held,
            _ns_or_0(record.updated_at),
            said,
            grown,
        )
        if derived is None:
            log.warning(
                "%s: a fill of %s derives no ID (%s at %s): not reported",
                worked.placement_id,
                grown,
                said,
                record.updated_at,
            )
            return "a fill derives no ID"
        kept = worked.pending[derived] = Kept(
            dict(
                placement_id=worked.placement_id,
                venue_account_code=worked.code,
                venue_order_id=order,
                venue_execution_id=derived,
                kind=kind,
                source=ops.EXECUTION_SOURCE_PRIMARY,
                quantity=grown,
                price=Money(price, worked.currency),
                trade_time_ns=_ns(at),
                trade_date=traded.isoformat(),
                finality=Finality(level=ops.FINALITY_LEVEL_FINAL, at_ns=_ns(at)),
                settlement_date=stated,
                computed_settlement_date=settles.date if computed else "",
                settlement_date_basis=basis_of(settles.basis) if computed else None,
                raw_record=self._raw(key),
                idempotency_key=fact_key(ops.FINALITY_LEVEL_FINAL, derived),
                execution_id_source=cast(Any, self._source(worked)),
            ),
            own,
            average,
        )
        return await self._reported(worked, derived, kept)

    def _booked(self, worked: Worked, fact: str, done: Any, kept: Kept) -> None:
        """A fill or bust the book answered held: counted on from, and in
        any later read of the book that is still behind it."""
        worked.executions[fact] = _recorded(done)
        worked.held += 1
        answered = self._answered.setdefault(worked.placement_id, {})
        answered[done.execution.execution_id] = done.execution
        taken = fact if kept.busts is None else kept.busts[0]
        worked._stands = [s for s in worked._stands if s.fact != taken]
        if kept.busts is None:
            if kept.average is not None:
                order = str(kept.asked["venue_order_id"])
                worked._averages[order] = (kept.filled, kept.average)
            worked._stands.append(
                _Stand(
                    fact,
                    worked.executions[fact],
                    str(kept.asked["venue_order_id"]),
                    kept.asked["quantity"],
                    kept.asked["price"].amount,
                    str(kept.asked["trade_date"]),
                )
            )
        self._count(worked)

    async def _busts(self, worked: Worked, order: str, filled: Decimal, key: str) -> str:
        """Each fill of a venue order beyond what the venue now states filled
        on it, the last first, busted. Why the book does not hold one; ""
        where it holds each."""
        for stands in reversed([s for s in worked._stands if s.order == order]):
            if self._held_of(worked, order)[0] <= filled:
                break
            fill, busted, traded = stands.fact, stands.execution_id, stands.traded
            kept = worked.pending[bust_id(fill)] = Kept(
                dict(
                    placement_id=worked.placement_id,
                    venue_account_code=worked.code,
                    venue_order_id=order,
                    venue_execution_id=bust_id(fill),
                    kind=ops.EXECUTION_KIND_VENUE_REPORTED,
                    source=ops.EXECUTION_SOURCE_PRIMARY,
                    quantity=Decimal(0),
                    price=Money(
                        round(worked.average or Decimal(0), self.price_places), worked.currency
                    ),
                    trade_date=traded,
                    supersedes=busted,
                    raw_record=self._raw(key),
                    idempotency_key=fact_key(None, bust_id(fill)),
                    execution_id_source=cast(Any, self._source(worked)),
                ),
                filled,
                busts=(fill, stands.quantity, traded),
            )
            if why := await self._reported(worked, bust_id(fill), kept):
                return why
        return ""

    async def _reported(self, worked: Worked, fact: str, kept: Kept) -> str:
        """A fill or bust on a placement sent, and counted once the book
        holds it: "" then, else why not. One it will not record is dropped,
        and the placement read from the book before the next is derived."""
        why, done = await self._told(worked.placement_id, fact, kept)
        if why:
            return why
        worked.pending.pop(fact, None)
        if isinstance(done, CommandRefused):
            if _conflict(done):
                worked._unshown = fact
            return f"the book refused it: {said(done)}"
        self._booked(worked, fact, done, kept)
        return ""

    def _source(self, worked: Worked) -> int:
        """The source a fact on the placement states its ID's: derived, as
        the Trader derives every fill's, unless the placement's first fill
        stated another. Then the first is kept, since the book refuses a
        fact under another source and the fill would be missing, and that
        is said once (one that stated none is taken as the venue's)."""
        derived = ops.EXECUTION_ID_SOURCE_DERIVED
        if worked.source in (0, derived):
            worked.source = derived
            return derived
        if not worked.source_said:
            worked.source_said = True
            log.warning(
                "%s: its first fill's ID was stated as the %s's; its later fills' "
                "derived IDs are stated the same, as the book keeps one source a placement",
                worked.placement_id,
                _SOURCE_WORDS.get(worked.source, "venue"),
            )
        return worked.source

    # ── A stated settlement date, and charges (0.31.0) ──────────────────

    async def _stated(self, venue: Venue, code: str, record: VenueOrder, traded: date) -> str:
        """The settlement date the venue states for an order's fill, where the
        adapter reads one; "" for none."""
        stated = getattr(venue, "stated_settlement", None)
        if stated is None:
            return ""
        try:
            said = await self._call(stated, code, record, traded)
        except (VenueRefused, VenueUnanswered) as failed:
            log.info("%s: the stated settlement date was not read: %s", code, failed)
            return ""
        return str(said or "")[:10]

    async def _charges(self, venue: Venue) -> None:
        """The charges the venue states apart from its orders (the module's
        **Charges**), for each placement ended and each venue-originated
        order filled within `CHARGE_POLLS` polls; and an accept's
        placement's charges kept unplaced, reported on it."""
        read = getattr(venue, "charges", None)
        if read is None:
            return
        ended = [w for w in self.working.values() if w.ended and w.charge_polls < CHARGE_POLLS]
        originated = [
            o
            for o in self.watched.orders.values()
            if o.fills and not o.adopted and o.charge_polls < CHARGE_POLLS
        ]
        for each in ended:
            each.charge_polls += 1
        for one in originated:
            one.charge_polls += 1
        codes = sorted({w.code for w in ended} | {o.code for o in originated})
        for code in codes:
            try:
                stated: list[VenueCharge] = await self._call(read, code)
            except (VenueRefused, VenueUnanswered) as failed:
                self._name("charges", code, f"the charges were not read: {said(failed)}")
                continue
            self._settled("charges", code)
            placed = {w.venue_order_id: w for w in ended if w.code == code and w.venue_order_id}
            unplaced = {o.venue_order_id: o for o in originated if o.code == code}
            for charge in stated:
                await self._charged_by(charge, placed, unplaced)

    async def _charged_by(
        self, charge: VenueCharge, placed: dict[str, Worked], unplaced: dict[str, Originated]
    ) -> None:
        """One stated charge, reported where it is one: a fee on a placement
        that ended with nothing filled (kind cancel where it was cancelled,
        else exchange); a commission on a placement's trade, or on a
        venue-originated order's, on no placement."""
        worked, originated = (
            placed.get(charge.venue_order_id),
            unplaced.get(charge.venue_order_id),
        )
        if charge.kind == "fee":
            if worked is None or worked.filled != 0 or worked.ended == "filled":
                return
            kind = ops.FEE_KIND_CANCEL if worked.ended == "cancelled" else ops.FEE_KIND_EXCHANGE
        elif charge.kind == "commission":
            kind = ops.FEE_KIND_COMMISSION
        else:
            return
        if charge.amount == 0 or (worked is None and originated is None):
            return
        held: Json = {
            "kind": ops.FeeKind.Name(kind),
            "amount": str(abs(charge.amount)),
            "currency": charge.currency or self.default_currency,
            "trade_date": charge.trade_date[:10],
            "settlement_date": charge.settlement_date[:10],
            "raw": charge.raw_key,
        }
        if originated is not None and worked is None:
            # Kept unplaced until an accept's placement names the order, and
            # sent again on it then.
            originated.charges[charge.charge_id] = held
            self.watched.save()
        await self._charge(worked.placement_id if worked else "", charge.charge_id, held)

    async def _charge(self, placement_id: str, charge_id: str, charge: Json) -> None:
        """A charge sent on a placement, or on none, once (`charged`)."""
        noted = f"{charge_id}|{placement_id}"
        if noted in self.charged:
            return
        # Noted once reported (0.37.0): a pod whose report is fenced, its
        # shard taken, or whose note fails after the report landed, leaves
        # the charge for the holder, which shares the folder and reports it
        # again under the same key; the book records a charge once per key
        # (PO 74).
        await self.report_charge(
            placement_id=placement_id,
            fee=Fee(
                kind=str(charge["kind"]),
                amount=Money(Decimal(str(charge["amount"])), str(charge["currency"])),
            ),
            trade_date=str(charge.get("trade_date") or ""),
            settlement_date=str(charge.get("settlement_date") or ""),
            raw_record=self._raw(str(charge.get("raw") or "")),
            idempotency_key=f"charge:{noted}",
        )
        self.charged.note(noted)

    # ── Accounts and the catalogue ──────────────────────────────────────

    async def _reached(self, venue: Venue) -> tuple[str, ...] | None:
        """The accounts the key reaches; None where the read failed."""
        try:
            reached: tuple[str, ...] = await self._call(venue.accounts)
        except (VenueRefused, VenueUnanswered) as failed:
            self._unread = self._unread or str(failed)
            self._show_error()
            log.warning("the accounts were not read: %s", failed)
            return None
        self.reached = reached
        return reached

    async def enable(self, code: str, why: Json) -> None:
        """Trading enabled on an account by the connectivity role's admin:
        noted in storage, kept as a trading record, and its catalogue
        published at once."""
        async with self._lock:
            venue = self._venue()
            self.enabled.note(code)
            if venue is not None:
                await self._call(venue.keep, "enabled", {"call": "enabling trading", **why})
        await self.publish(fresh=True)

    async def publish(self, fresh: bool = False) -> None:
        """Each venue account code's catalogue, where it changed since the
        last published (W11.20)."""
        venue = self._venue()
        if venue is None:
            return
        stated_at = _ns(self._now())
        environment = str(getattr(venue, "environment", "") or "")
        for code in sorted(await self._reached(venue) or ()):
            offered = self.catalogue_of(venue, code)
            types = self.placement_types(venue, code)
            said = (offered, environment, types)
            if code in self.published and self.published[code] == said:
                continue
            await self.report_venue_catalogue(
                catalogue=VenueCatalogue(
                    venue_account_code=code,
                    # The environment the session reached (contract v26).
                    environment=environment,
                    # The venue takes no execution acknowledgement, BN or Q
                    # (contract v23): a DK's ems is told the venue is not.
                    execution_acknowledgement=ops.EXECUTION_ACKNOWLEDGEMENT_NONE,
                    order_types=[
                        VenueOrderType(
                            order_type=ops.OrderType.Name(each),
                            times_in_force=[ops.TimeInForce.Name(t) for t in tifs],
                            stated_at_ns=stated_at,
                        )
                        for each, tifs in offered
                    ],
                    # The placement types it takes (contract v27, W11.20):
                    # DMA and those its adapter states; none read-only.
                    placement_types=[ops.PlacementType.Name(t) for t in types],
                )
            )
            self.published[code] = said

    # ── Running ─────────────────────────────────────────────────────────

    async def on_start(self) -> None:
        """Its trading files not given read from storage, its latency sent
        through it, and, where its venue is set up, the book read (`start`)
        before anything is heard."""
        self._from_storage()
        if self.latency is not None and getattr(self.latency, "role", None) is None:
            self.latency.role = self
        if self._venue() is not None and not self.started.is_set():
            await self.start()
            self.started.set()

    async def on_stop(self) -> None:
        """Stopped -- its sidecar lost, or the plugin stopping: what it held
        of the book is forgotten, so that admitted again, by Register, it
        reads the book afresh on start (`start`) rather than work on what
        it knew when deposed. A subclass's `on_stop` calls this one."""
        self.started.clear()
        self._noted = None
        self.working.clear()
        self.held.clear()
        self.decided.clear()
        self.venue_orders.clear()
        self.instructions.clear()
        self._instructed.clear()
        self._heard.clear()
        self.published.clear()
        self.watermark = None
        self._first_read = set()
        self._unbooked.clear()
        self._unseen.clear()
        self._answered.clear()
        self._telling.clear()
        self._accepted.clear()
        self._owed.clear()

    def _from_storage(self) -> None:
        """The trading files it was not given, read from the plugin's
        storage now it has registered: its shard's own folder on a shard of
        its instance (step 3d, item 30). Kept as they are where no storage
        is granted."""
        from ... import edge

        self._unsafe = ""
        sent, enabled, originated = trading_files(edge.storage_dir())
        if sent is None or enabled is None:
            if edge._sharded():
                # Fails safe (PO 72): what it sent would be held in memory
                # only, so a pod taking its shard over could send a placement
                # again; none is sent, each held, until storage is granted.
                self._unsafe = (
                    "no storage is granted to this instance, which runs as shards or with a "
                    "standby: a pod taking its shard over could send a placement again, so "
                    "placements are held, none sent; grant it storage (MERIDIAN_STORAGE_DIR)"
                )
                self.shown.error = self._unsafe
                log.error("%s", self._unsafe)
            return
        no_sent, no_enabled, no_watched, no_charged = self._not_given
        if no_sent:
            self._sent = Sent(sent)
        if no_enabled:
            self.enabled = Sent(enabled)
        if no_watched:
            self.watched = Watched(originated)
        if no_charged:
            self.charged = Sent(charged_file(edge.storage_dir()))

    async def run(self) -> None:
        """Once its venue is set up, the book read where `on_start` could not,
        then the venue's orders polled every `poll_seconds`, until
        cancelled. Placements and instructions are heard meanwhile
        (`on_placement_changed`, `on_trading_instruction_changed`,
        `on_execution_recorded`)."""
        self._running = True
        try:
            if not self.started.is_set():
                while self._venue() is None:
                    await asyncio.sleep(1)
                await self.start()
                self.started.set()
            while True:
                try:
                    await self.poll()
                    await self.publish()
                except MeridianError as failed:
                    self._unread = said(failed)
                    self._show_error()
                    log.warning("this poll stopped: %s", failed)
                await self._until_due(self._every())
        finally:
            self._running = False

    def _every(self) -> float:
        """The seconds between two polls, as set now."""
        every = self.poll_seconds
        return every() if callable(every) else every

    async def _until_due(self, seconds: float) -> None:
        """Until the next poll, what is heard taken up as it comes."""
        due = asyncio.ensure_future(asyncio.sleep(seconds))
        try:
            while not due.done():
                woken = asyncio.ensure_future(self._awake.wait())
                try:
                    await asyncio.wait({due, woken}, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    woken.cancel()
                if self._awake.is_set():
                    self._awake.clear()
                    async with self._lock:
                        await self._take_up()
                        await self._settle()
            await due
        finally:
            due.cancel()


def _current(order: ops.Order | None, placement: ops.Placement) -> ops.Placement:
    """A placement as its order's record holds it, else as it was heard."""
    held = order.placements if order is not None else ()
    return next((p for p in held if p.placement_id == placement.placement_id), placement)


def _late(asked: Sequence[ops.ChangeRequest]) -> list[ops.ChangeRequest]:
    """Of the changes asked for, in turn: each replace still open that a later
    change was refused after."""
    refused = [r.outcome == ops.CHANGE_REQUEST_OUTCOME_REJECTED for r in asked]
    last = max((at for at, each in enumerate(refused) if each), default=0)
    return [
        request
        for request in asked[:last]
        if request.outcome == ops.CHANGE_REQUEST_OUTCOME_PENDING
        and request.placement_change.kind == ops.PLACEMENT_CHANGE_KIND_REPLACE
    ]


def _leaves_out(change: ops.PlacementChange, earlier: ops.PlacementChange) -> bool:
    """Whether a replace says nothing of something an earlier one asked for."""
    says = {field.name for field, _ in change.ListFields()}
    return any(field.name not in says for field, _ in earlier.ListFields())


@dataclass(frozen=True)
class _Listed:
    """A placement's order at the venue as just listed, the raw record's key,
    and what the orders it replaced had filled."""

    order: VenueOrder
    key: str
    before: Decimal


def _behind(worked: Worked, listed: VenueOrder) -> bool:
    """Whether an order is listed at the quantity it had before the last
    replace made in place, which changed it and was never seen listed."""
    before, after = worked.unlisted or (None, None)
    return before != after and listed.quantity == before


def _figure(
    venue: Venue, worked: Worked, listed: _Listed, total: Decimal
) -> tuple[Decimal | None, str]:
    """The quantity a replace asks the venue for, so the placement comes to
    `total`: the present order's own, and the change in the placement's
    total. And why nothing may be sent, else "": where what the venue would
    make of the figure is not known, none is sent."""
    own, booked = listed.order.quantity, Trader._held_of(worked, worked.venue_order_id)[0]
    filled = max(listed.order.filled, booked)
    meaning = getattr(venue, "replace_quantity", "")
    # What the venue's orders come to in all: the book's total, or the one
    # asked for where the venue took it and the book was not told.
    now = None if own is None else own + listed.before
    changed = total not in (worked.quantity, now)
    figure = own + total - worked.quantity if changed and own is not None else own
    if getattr(venue, "quantity_left_out", False) and _behind(worked, listed.order):
        return figure, (
            f"the venue does not list the last replace yet: its order is for {own} there,"
            " and no quantity can be left out; ask again"
        )
    if now is not None and now not in (total, worked.quantity):
        return figure, (
            f"the venue's orders come to {now} and the book's placement to"
            f" {worked.quantity}: they do not agree, so nothing is sent; look at both"
        )
    if meaning == "none":
        return figure, "the venue takes no quantity on a replace" if changed else ""
    if not changed and getattr(venue, "quantity_left_out", False):
        return figure, ""
    if figure is None:
        return None, "the venue states no quantity for its order, and one is to be sent"
    if figure <= filled:
        return figure, f"its order has filled {filled}, and {figure} would be asked for"
    if meaning == "leaves" and filled:
        return figure, (
            f"its order has filled {filled}, and the venue takes what is left: a fill"
            " on the way would be ordered again"
        )
    if meaning not in ("total", "leaves") and (filled or listed.before):
        return figure, (
            f"{filled + listed.before} has filled, and the adapter does not declare what a"
            " quantity counts (`replace_quantity`)"
        )
    return figure, ""


def _to_cancel(worked: Worked) -> bool:
    """Whether the `ems` asked for a cancel of an order that works, which the
    venue has neither taken nor refused."""
    order = worked.venue_order_id
    done = worked.ended or worked.ending or worked.cancel_sent
    return worked.cancel_asked and bool(order) and not done and worked.cancelling != order


def _cancel_passed(placement: ops.Placement) -> bool:
    """Whether the book has closed each cancel the desk asked for, and the
    desk asked for something else after the last."""
    asked = [r for r in placement.change_requests if not _by_a_stop(r)]
    cancel = ops.PLACEMENT_CHANGE_KIND_CANCEL
    cancels = [r for r in asked if r.placement_change.kind == cancel]
    opened = any(r.outcome == ops.CHANGE_REQUEST_OUTCOME_PENDING for r in cancels)
    return bool(cancels) and not opened and asked[-1] is not cancels[-1]


def _by_a_stop(request: ops.ChangeRequest) -> bool:
    """Whether a change is a cancel this plugin made under a stop, and told
    the book of: the book records it as the venue's, and any other as asked by
    a person or a plugin. Nothing asks the `Trader` for it."""
    return request.entry.actor.HasField("venue")


def _followed(worked: Worked) -> bool:
    """Whether a placement's order is still read at the venue: until it
    ended, or, filled, was looked at `ENDED_POLLS` times for a bust."""
    return not worked.ended or (worked.ended == "filled" and worked.ended_polls < ENDED_POLLS)


def _limit_of(placement: ops.Placement, order: ops.Order) -> ops.Money | None:
    """The limit a placement works at: its own, else its order's, since the
    book takes one that states none."""
    if placement.HasField("limit_price"):
        return placement.limit_price
    return order.limit_price if order.HasField("limit_price") else None


def _asked(placement: ops.Placement, order: ops.Order, symbol: str) -> Asked:
    price = _limit_of(placement, order)
    stop = order.stop_price if order.HasField("stop_price") else None
    return Asked(
        placement_id=placement.placement_id,
        symbol=symbol,
        side=order.side,
        order_type=order.order_type,
        time_in_force=placement.time_in_force or order.time_in_force,
        quantity=as_decimal(placement.quantity),
        limit=None if price is None else as_decimal(price.amount),
        stop=None if stop is None else as_decimal(stop.amount),
        expire_date=order.expire_date,
        expire_time_ns=int(order.expire_time_ns),
    )


def basis_of(basis: ops.DateBasis) -> DateBasis:
    """The date read's basis, as the SDK's DateBasis carries it on a fill."""
    rule = basis.rule
    return DateBasis(
        rule=DateRuleRef(kind=rule.kind, subject=rule.subject, version=rule.version),
        calendars=list(basis.calendars),
    )


def trading_files(base: Path | None) -> tuple[Path | None, Path | None, Path | None]:
    """Where the placements sent, the accounts trading is enabled on, and
    the venue-originated orders are noted: `trading/sent.json`,
    `trading/enabled.json` and `trading/originated.json` in storage. From
    0.37.0 a `Sent` notes each name as a file of its own beside its file
    (`trading/sent/<pid>`), reading the file and never writing it again."""
    if base is None:
        return None, None, None
    held = base / "trading"
    return held / "sent.json", held / "enabled.json", held / "originated.json"


def charged_file(base: Path | None) -> Path | None:
    """Where the charges reported are noted (0.31.0): `trading/charged.json`
    in storage."""
    return None if base is None else base / "trading" / "charged.json"
