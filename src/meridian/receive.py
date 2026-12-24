"""Hearing what the plugin's roles hear (W4.3): seed, follow, catch up.

The sidecar sends one stream per plugin of the rows its roles hear, within
its read scope: each item a row's message in plugin-facing form beside what
is known of it, or a `Lost` where the sidecar dropped deliveries it knows
of. Deliveries are at most once, so the stream alone cannot be trusted to be
whole, and a plugin catches up from the store, never from the bus
(spec/plugins-hear-and-read, Q1).

This is where that is done, once, for every plugin. Each delivery of a record
names its partition, its number there, and the number of the previous change
the same row made for the same account; this keeps, per row and account, the
point up to which it has what the store holds. A delivery continuing from
that point is handed on. One that does not, a `Lost`, a stream that broke, or
an account entering the read scope, is a read of the changes since, by the
row's own query (matrix/scoped.tsv's `caught_up_by`), handed on marked
`caught_up` before anything heard after it. A plugin's handler sees each
change once and in order, or is told it was caught up, and never sees a
number: the journal is taken off what it is handed.

From step 3d the book has several partitions, and a number is compared
within its partition only. An account's own read is answered at its own
partition's head; a watermark naming several partitions places no account
by itself, so an account nothing says the partition of is had nowhere until
it is heard of. An account moved to another partition (`MoveAccount`, W9.8)
is numbered afresh there: a delivery, or a record read, in a partition the
account is not had in is never taken for one had already. It prompts the
account's read, the account is had in the new partition from where that
read was answered, and what it was had to in the partition it left is kept
for the reads after.

A record carries its whole new state (Q2), so handing one on twice changes
nothing a handler keeps, and where reading a page at a time cannot say
exactly where the store was, a change may be handed on twice rather than
never.

From contract v18 the lake's rows (`CONFLATED`: a price or a bar recorded, a
want and its withdrawal, and from v19 a quote recorded) arrive on the same
stream latest value first per key: under load the sidecar drops a superseded
value rather than queueing it, so a gap between two of them is no loss, and
no journal numbers them. Each is handed on as heard, unless one recorded
after it under the same key was handed on already: a price's key its
dataset, subjects, venue, kind and, from v19, the asset it is in; a bar's
its dataset, subjects, venue and interval start; a quote's its dataset,
subjects, venue and asset (W10.5); and a row's place its sequence in its
dataset, which the lake gives. A price, a bar or a quote is heard for the
subjects the plugin names, and on its start, after a `Lost` naming it and
after a broken stream it is read again, latest first, by its query
(`caught_up_by`, every dataset side by side, as the stream delivers them),
handed on marked `caught_up`. Each is handed on with the dataset it came
from (`Heard.dataset`), as the catalogue declares it, which the lake's
answer names once rather than on every row (spec/the-lake, requirement 6):
learned once from `list_datasets`, where the plugin may list them.

From contract v19 a trade recorded (`UNCONFLATED`) arrives in full: none is
dropped for a later one, so every one is handed on, each once, in its
dataset's order. What the plugin has had is the watermark it last saw, per
dataset the sequence of the last trade handed on. After a `Lost` naming
the row, and after a broken stream, the trades recorded after that
watermark are read (`caught_up_by`, `after_watermark`, for the subjects
named, every dataset side by side), a late or out-of-sequence print among
them, and handed on marked `caught_up` before anything heard after. A
dataset none of whose trades the plugin has had yet has no watermark to
read after, and nothing is read of it; on its start nothing is read, since
there is no latest trade to seed with: a plugin wanting the day's trades
reads them by range (`list_trades`).

From contract v24 an instrument replaced (`SEQUENCED`, W3.8) is reference
data heard by every role whatever its scope: no account and no journal, each
event numbered by the instrument store (`InstrumentReplacedEvent.sequence`,
monotonic per deployment). What the plugin has had is the last sequence
handed on. On its start every replacement is read (`list_replacements`, after
sequence 0, page by page until a read answers none), handed on marked
`caught_up` when seeding; after a `Lost` naming the row, and after a broken
stream, those after the last sequence handed on, in sequence, before anything
heard after; and one heard at or below it is not handed on again. As GLEIF's
Golden Copy delta files are read after the last delta applied, and FIX's
resend request asks again from BeginSeqNo (7) (W4.3, W3.22).
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import logging
from collections.abc import Awaitable, Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Generic, TypeVar

import grpc

from meridian.plugin.v1 import operations_pb2 as ops

from . import bounds
from .client import READ_DEADLINE
from .errors import CallFailed, MeridianError, NotGranted
from .operations import (
    CONFLATED,
    DELIVERED,
    SEQUENCED,
    UNCONFLATED,
    ConflatedRow,
    DeliveredRow,
    SequencedRow,
    SubjectRef,
)

if TYPE_CHECKING:
    from .client import Plugin

#: What a stream's read answers once the stream has ended.
_EOF: Any = grpc.aio.EOF  # type: ignore[attr-defined]

_log = logging.getLogger("meridian.receive")


def catch_up_page(row: DeliveredRow) -> int:
    """How many records one catch-up read asks for at a time: the most the
    store answers in one, its query's page_size bound in the data dictionary
    (W2.7, W9.10)."""
    bound: bounds.Range = getattr(bounds, f"{row.caught_up_by.upper()}_REQUEST_PAGE_SIZE_RANGE")
    return bound.most


Message = TypeVar("Message")


#: How long to wait before opening the stream again after it broke, doubling
#: to the most, so a sidecar restarting is not asked a thousand times.
RETRY_SECONDS = 0.5
RETRY_MOST_SECONDS = 15.0

#: How long a stream just opened is watched for a refusal arriving with its
#: headers, before the store is read.
REFUSAL_WAIT_SECONDS = 0.1
REFUSAL_WAIT_TICKS = 10

#: How many reads one delivery may prompt before it is handed on as it is: a
#: store changing faster than it can be read is caught up with by the next.
CATCH_UP_TRIES = 3

#: How long a stream naming the lake's rows for subjects, or carrying a
#: view, may hear nothing before it is taken for one whose far end restarted
#: without breaking it, and opened again (SDK 0.36.0): the lake behind the
#: sidecar killed abruptly left a plugin's stream open and silent for six
#: hours (2026-11-09). Each quiet reopen that hears nothing doubles the
#: wait, to the most, and anything heard brings it back to the first, so a
#: market closed for the weekend costs a reopen every quarter of an hour.
QUIET_SECONDS = 60.0
QUIET_MOST_SECONDS = 900.0

#: Each read a stream catches up by is given this long to answer (SDK
#: 0.36.0): a far end that stopped answering fails the read, and the stream
#: is opened again, rather than holding it for ever.
READ_SECONDS = 60.0

#: The stream's statuses that say it broke rather than that it was refused.
_BROKEN = (
    grpc.StatusCode.UNAVAILABLE,
    grpc.StatusCode.CANCELLED,
    grpc.StatusCode.UNKNOWN,
    grpc.StatusCode.INTERNAL,
    grpc.StatusCode.DEADLINE_EXCEEDED,
    grpc.StatusCode.ABORTED,
)


@dataclass(frozen=True)
class Heard(Generic[Message]):
    """One change a row's handler is handed.

    `message` is the row's message in plugin-facing form, its whole new
    state (a position, a statement), with the store's numbers taken off.
    `caught_up` says it was read from the store rather than heard: when the
    plugin started, after a gap or a loss, after the stream broke, or when an
    account entered its read scope. `own` says the plugin's own act caused it
    (Q6); `cause` is the store's record of who did, where it has one. The
    rest is the envelope's, empty for what was read.

    From contract v18, `dataset` is the dataset a price or a bar came from,
    and from v19 a trade or a quote, as its instance's catalogue declares it
    -- its vendor, its aggregator and the instance serving it (spec/the-lake,
    requirement 6); None for any other row, and where the plugin may not
    list the datasets.
    """

    row: str
    message: Message
    caught_up: bool = False
    own: bool = False
    cause: ops.ChangeCause | None = None
    message_id: str = ""
    correlation_id: str = ""
    causation_id: str = ""
    published_at_ns: int = 0
    dataset: ops.DatasetRef | None = None


Handler = Callable[[Heard[Any]], Awaitable[None]]


async def _handing(handler: Handler, heard: Heard[Any]) -> None:
    """A handler handed one change, its own acts held to no deadline of the
    stream's (READ_DEADLINE is the stream's reads', SDK 0.36.0)."""
    token = READ_DEADLINE.set(None)
    try:
        await handler(heard)
    finally:
        READ_DEADLINE.reset(token)


#: True while the stream's first seeding is handed on (SDK 0.35): a role
#: class whose `seed` is False is not handed it, though another class
#: hearing the same row is (spec/each-role-is-one-generated-class, ruling
#: 1013).
seeding: contextvars.ContextVar[bool] = contextvars.ContextVar("seeding", default=False)


@dataclass
class _Point:
    """Where a row's changes for one account are had to: everything numbered
    at or below `floor` in `partition` was read, and `last` is the last heard
    above it. `left` is where it was had to in each partition the account
    was in before (step 3d: an account moves between the book's partitions,
    W9.8, and its records there keep their numbers)."""

    partition: str
    floor: int
    last: int
    left: dict[str, int] = field(default_factory=dict)

    @property
    def had(self) -> int:
        return max(self.floor, self.last)

    def marks(self) -> dict[str, int]:
        """What is had, by partition: what a read since it asks after."""
        return {**self.left, self.partition: self.had}

    def has(self, journal: Any) -> bool:
        """Whether a change numbered so was had already. One in a partition
        the account was never had in was not: a number of one partition says
        nothing of another's."""
        return bool(journal.sequence <= self.marks().get(journal.partition, -1))

    def moved(self, partition: str, floor: int) -> _Point:
        """The point in the partition the account continues in."""
        left = {held: had for held, had in self.marks().items() if held != partition}
        return _Point(partition, floor, floor, left)

    def continues(self, previous: int) -> bool:
        """Whether a change whose previous change for the account is
        `previous` follows on from what is had."""
        if self.last > self.floor:
            return previous == self.last
        return previous <= self.floor


def _at(message: Any, path: tuple[str, ...]) -> str:
    """The string at a dotted path in a message, empty where it is unset,
    and empty for no path: a row naming no account (contract v22) keeps its
    changes under no account, each following the row's last."""
    if not path:
        return ""
    held = message
    for part in path:
        held = getattr(held, part)
    return str(held)


def _without_numbers(message: Any) -> None:
    """Take every JournalRef off a message, wherever it sits: a plugin's
    handler never sees a number (W4.3)."""
    for described, value in message.ListFields():
        if described.message_type is None:
            continue
        if described.message_type.full_name == ops.JournalRef.DESCRIPTOR.full_name:
            message.ClearField(described.name)
        elif hasattr(value, "ListFields"):
            _without_numbers(value)
        else:
            for each in value:
                _without_numbers(each)


def _sequence_of(watermark: ops.Watermark, partition: str) -> int:
    return next(
        (held.sequence for held in watermark.partitions if held.partition == partition), 0
    )


def _partition_of(
    answered: Mapping[str, int], heard_in: str, recorded: set[str], point: _Point | None
) -> str | None:
    """The partition an account's changes are numbered in, as a read says
    it, or None where it does not: never a guess (step 3d).

    A read answered at one partition names it: an account's own read is
    answered at its partition's head alone, and a store of one partition has
    no other. A watermark naming several does not say which is the
    account's, so it is the one the delivery that prompted the read named,
    else the one every record read of the account is in, else the one it was
    had in. With none of those the account is left with no point: its next
    delivery names its partition, and is read for. Taking the watermark's
    first partition had an account in `P1` had to `P0`'s head, and its first
    changes passed over for good (e2e-orders, 2026-11-14)."""
    if len(answered) == 1:
        return next(iter(answered))
    if heard_in:
        return heard_in
    if len(recorded) == 1:
        return next(iter(recorded))
    if point is not None:
        return point.partition
    return None


class _Follower:
    """The rows a plugin follows, and where it has each to."""

    def __init__(
        self, plugin: Plugin, rows: list[DeliveredRow], handlers: Mapping[str, Handler]
    ) -> None:
        self.plugin = plugin
        self.rows = rows
        self.handlers = handlers
        self.by_arm = {row.arm: row for row in rows}
        self.points: dict[tuple[str, str], _Point] = {}
        # Per row, where the last read of the whole scope was answered, by
        # partition: what an account never heard of is had to.
        self.read_to: dict[str, dict[str, int]] = {row.name: {} for row in rows}
        self.lock = asyncio.Lock()

    # ── Reading the store ─────────────────────────────────────────────────

    async def _read(
        self, row: DeliveredRow, account: str, since: dict[str, int] | None
    ) -> tuple[list[Any], dict[str, int]]:
        """Every record the row's query answers since `since` for `account`
        (every account in the scope when empty), and where its first page was
        answered: the point everything it returned is had to at least. A row
        naming no account (contract v22: the trading instructions, its
        `account_param` empty) is read whole, its query given no account."""
        method = getattr(self.plugin._acts, row.caught_up_by)
        scoped = {row.account_param: account} if row.account_param else {}
        watermark = (
            None
            if not since
            else ops.Watermark(
                partitions=[
                    ops.PartitionSequence(partition=partition, sequence=sequence)
                    for partition, sequence in sorted(since.items())
                ]
            )
        )
        records: list[Any] = []
        answered: dict[str, int] | None = None
        cursor = ""
        size = catch_up_page(row)
        while True:
            page = await method(**scoped, since=watermark, page_size=size, cursor=cursor)
            if answered is None:
                answered = {held.partition: held.sequence for held in page.watermark.partitions}
            records.extend(getattr(page, row.records))
            cursor = page.next_cursor
            if not cursor:
                break
        records.sort(key=lambda record: getattr(record, row.record_journal).sequence)
        return records, answered or {}

    def _as_message(self, row: DeliveredRow, record: Any) -> Any:
        """A record read from the store as the row's message."""
        if not row.within:
            message = row.message()
            message.CopyFrom(record)
            return message
        message = row.message()
        getattr(message, row.within).CopyFrom(record)
        if "journal" in row.message.DESCRIPTOR.fields_by_name:
            message.journal.CopyFrom(getattr(record, row.record_journal))
        return message

    async def _apply(
        self,
        row: DeliveredRow,
        records: list[Any],
        answered: dict[str, int],
        accounts: set[str] | None,
        handing: bool = True,
        heard_in: str = "",
    ) -> None:
        """Records read, handed on and had: every account they name, and each
        of `accounts`, is had to where the read was answered in its own
        partition. `heard_in` is the partition a delivery that prompted the
        read named for its account."""
        named = {_at(record, row.record_account) for record in records}
        # What each account was had to before: a record at or below it in
        # its partition was handed on already, by a read or as heard.
        had = {
            account: point for (name, account), point in self.points.items() if name == row.name
        }
        for account in named | (accounts or set()):
            point = self.points.get((row.name, account))
            partition = _partition_of(
                answered,
                heard_in,
                {
                    getattr(record, row.record_journal).partition
                    for record in records
                    if _at(record, row.record_account) == account
                },
                point,
            )
            if partition is None:
                continue
            floor = answered.get(partition, 0)
            if point is None:
                self.points[(row.name, account)] = _Point(partition, floor, floor)
            elif point.partition != partition:
                self.points[(row.name, account)] = point.moved(partition, floor)
            elif floor > point.had:
                self.points[(row.name, account)] = _Point(partition, floor, floor, point.left)
            # And in each partition it left, to where this read was answered
            # there: a read of the whole scope names them.
            placed = self.points[(row.name, account)]
            placed.left = {
                held: max(had, answered.get(held, 0)) for held, had in placed.left.items()
            }
        if not handing:
            return
        for record in records:
            journal = getattr(record, row.record_journal)
            before = had.get(_at(record, row.record_account))
            if before is not None and before.has(journal):
                continue
            await self._hand(row, self._as_message(row, record), caught_up=True)

    async def seed(self, *, handing: bool | Collection[str]) -> None:
        """Every row's records across the read scope, as the store holds them
        now: the plugin's start, handed on where `handing` (every row, or the
        rows it names)."""
        for row in self.rows:
            records, answered = await self._read(row, "", None)
            self.read_to[row.name] = answered
            hands = handing if isinstance(handing, bool) else row.name in handing
            await self._apply(row, records, answered, None, hands)

    async def catch_up(self, row: DeliveredRow, account: str, heard_in: str = "") -> None:
        """One account's changes since the last it had, handed on; `heard_in`
        the partition of the delivery that prompted it, where one did."""
        point = self.points.get((row.name, account))
        since = None if point is None else point.marks()
        records, answered = await self._read(row, account, since)
        await self._apply(row, records, answered, {account}, heard_in=heard_in)

    async def catch_up_all(self, names: set[str] | None = None) -> None:
        """Every account's changes since the least any has, for the rows
        named or all: what a loss, or a broken stream, may have taken."""
        for row in self.rows:
            if names is not None and row.name not in names:
                continue
            since = dict(self.read_to[row.name])
            for (name, _), point in self.points.items():
                if name == row.name:
                    for partition, mark in point.marks().items():
                        since[partition] = min(since.get(partition, mark), mark)
            records, answered = await self._read(row, "", since)
            self.read_to[row.name] = answered
            had = {account for (name, account) in self.points if name == row.name}
            await self._apply(row, records, answered, had)

    def forget(self, accounts: set[str]) -> None:
        """Accounts that left the read scope: nothing more is heard of them."""
        for key in [key for key in self.points if key[1] in accounts]:
            del self.points[key]

    # ── Following ─────────────────────────────────────────────────────────

    async def _hand(
        self, row: DeliveredRow, message: Any, *, caught_up: bool, meta: Any = None
    ) -> None:
        cause = message.cause if message.HasField("cause") else None
        if meta is not None and meta.HasField("cause"):
            cause = meta.cause
        given = type(message)()
        given.CopyFrom(message)
        _without_numbers(given)
        await _handing(
            self.handlers[row.name],
            Heard(
                row=row.name,
                message=given,
                caught_up=caught_up,
                own=bool(meta.own)
                if meta is not None
                else cause is not None
                and cause.instance_id == self.plugin.identity.instance_id,
                cause=cause,
                message_id=meta.message_id if meta is not None else "",
                correlation_id=meta.correlation_id if meta is not None else "",
                causation_id=meta.causation_id if meta is not None else "",
                published_at_ns=meta.published_at_ns if meta is not None else 0,
            ),
        )

    async def delivered(self, delivery: ops.Delivery) -> None:
        which = delivery.WhichOneof("item")
        if which is None:
            return
        if which == "lost":
            lost = delivery.lost
            _log.warning(
                "the sidecar dropped %s deliveries of %s; catching up",
                lost.dropped or "some",
                ", ".join(lost.rows) or "every row",
            )
            await self.catch_up_all(set(lost.rows) if lost.rows else None)
            return
        row = self.by_arm.get(which)
        if row is None:
            return
        message = getattr(delivery, which)
        journal = delivery.meta.journal
        account = _at(message, row.account)
        key = (row.name, account)
        for _ in range(CATCH_UP_TRIES):
            point = self.points.get(key)
            if point is None and journal.previous_sequence == 0:
                # The first change this row ever made for the account.
                point = self.points[key] = _Point(journal.partition, 0, 0)
            # Numbers are compared within a partition only: an account moved
            # to another (step 3d, W9.8) is numbered afresh there, so a
            # delivery in a partition its point does not name is read for.
            if point is not None and point.partition == journal.partition:
                if journal.sequence <= point.had:
                    return
                if point.continues(journal.previous_sequence):
                    break
            await self.catch_up(row, account, journal.partition)
        else:
            _log.warning(
                "%s for %s changed faster than it could be read; handing it on as heard",
                row.name,
                account or "no account",
            )
        point = self.points.get(key)
        if point is None:
            point = self.points[key] = _Point(journal.partition, 0, 0)
        elif point.partition != journal.partition:
            point = self.points[key] = point.moved(journal.partition, 0)
        if journal.sequence <= point.had:
            return
        point.last = journal.sequence
        await self._hand(row, message, caught_up=False, meta=delivery.meta)


class _Latest:
    """The rows heard latest value first (contract v18), and the latest of
    each key handed on; and what both they and the rows heard in full
    (`_InFull`) share, the datasets they name."""

    def __init__(
        self,
        plugin: Plugin,
        rows: list[ConflatedRow],
        handlers: Mapping[str, Handler],
        subjects: tuple[str, ...],
    ) -> None:
        self.plugin = plugin
        self.rows = rows
        self.handlers = handlers
        self.subjects = subjects
        self.by_arm = {row.arm: row for row in rows}
        # A row's key (W10.5) -> the sequence in its dataset handed on.
        self.handed: dict[tuple[Any, ...], int] = {}
        # The datasets as their catalogue entries declare them, and those a
        # listing was asked for.
        self.datasets: dict[str, ops.DatasetRef] = {}
        self.asked: set[str] = set()

    @staticmethod
    def _meta(row: ConflatedRow, message: Any) -> Any:
        """The observation's envelope, where the row carries one."""
        if not row.within:
            return None
        return getattr(message, row.within).meta

    async def _dataset(self, name: str) -> ops.DatasetRef | None:
        """The dataset `name` as its catalogue entry declares it, listed once
        for each dataset not yet held: a dataset declared since is learned
        when first heard."""
        if not name:
            return None
        if name not in self.datasets and name not in self.asked:
            self.asked.add(name)
            try:
                answer = await self.plugin._acts.list_datasets()
            except MeridianError as failed:
                _log.info("the datasets could not be listed (%s); heard without them", failed)
            else:
                for held in answer.datasets:
                    self.datasets[held.dataset] = held
        return self.datasets.get(name)

    @staticmethod
    def _asset(*amounts: Any) -> str:
        """The asset the first of `amounts` that is set is in: its cash
        instrument, or its ISO 4217 code where only that is named."""
        for money in amounts:
            if money.instrument_id or money.currency_code:
                return str(money.instrument_id or money.currency_code)
        return ""

    @classmethod
    def _key(cls, row: ConflatedRow, record: Any) -> tuple[Any, ...]:
        """The key a row is delivered latest value first by (W10.5): its
        dataset, subjects, venue and series key (a chain's rows name their
        series by it, under one underlying), and what each kind of row adds:
        a price's kind and asset (the asset from contract v19, so BTC priced
        in USD and in USDC on one venue are two values; none where a v29
        price is a yield or a spread), a quote's asset, a rate's kind,
        tenor, maturity and convention (v27), a statistic's kind and
        business date (v28), a listed series nothing more (v28), and any
        other row -- a bar -- its interval start.

        0.35.2 read every row with a `kind` as a price, so a rate or a
        statistic, which has a kind and no price, failed the stream on every
        delivery (SDK 0.35.3)."""
        meta = record.meta
        held = record.DESCRIPTOR.name
        which: tuple[Any, ...]
        if held == "Price":
            which = (record.kind, cls._asset(record.price))
        elif held == "Quote":
            which = (cls._asset(record.bid, record.ask),)
        elif held == "Rate":
            which = (
                record.kind,
                record.tenor.count,
                record.tenor.unit,
                record.maturity_date,
                record.convention.SerializeToString(deterministic=True),
            )
        elif held == "Statistic":
            which = (record.kind, meta.business_date)
        elif held == "ListedSeries":
            which = ()
        else:
            which = (meta.valid_from_ns,)
        return (
            row.name,
            meta.source.dataset,
            tuple(subject.entity_id for subject in meta.subjects),
            meta.source.venue_id,
            tuple(key.SerializeToString(deterministic=True) for key in meta.series_key),
            *which,
        )

    async def hand(
        self, row: ConflatedRow, message: Any, *, caught_up: bool, meta: Any = None
    ) -> None:
        """One row handed on, unless one recorded after it under its key was."""
        observation = self._meta(row, message)
        if observation is not None:
            key = self._key(row, getattr(message, row.within))
            if observation.sequence:
                if self.handed.get(key, 0) >= observation.sequence:
                    return
                self.handed[key] = observation.sequence
        await self._give(row, message, observation, caught_up=caught_up, meta=meta)

    async def _give(
        self,
        row: ConflatedRow,
        message: Any,
        observation: Any,
        *,
        caught_up: bool,
        meta: Any = None,
    ) -> None:
        """One row handed to its handler, with the dataset it came from."""
        dataset = (
            None if observation is None else await self._dataset(observation.source.dataset)
        )
        own = (
            bool(meta.own)
            if meta is not None
            else observation is not None
            and observation.source.instance_id == self.plugin.identity.instance_id
        )
        given = type(message)()
        given.CopyFrom(message)
        await _handing(
            self.handlers[row.name],
            Heard(
                row=row.name,
                message=given,
                caught_up=caught_up,
                own=own,
                message_id=meta.message_id if meta is not None else "",
                correlation_id=meta.correlation_id if meta is not None else "",
                causation_id=meta.causation_id if meta is not None else "",
                published_at_ns=meta.published_at_ns if meta is not None else 0,
                dataset=dataset,
            ),
        )

    async def delivered(self, delivery: ops.Delivery) -> None:
        which = delivery.WhichOneof("item")
        row = self.by_arm.get(which or "")
        if row is not None:
            await self.hand(
                row, getattr(delivery, row.arm), caught_up=False, meta=delivery.meta
            )

    async def read(self, names: set[str] | None = None) -> None:
        """Each row about subjects read again, latest first, for the subjects
        named, every dataset side by side: the plugin's start, a loss, a
        broken stream. A row no query reads again, a want, is not."""
        if not self.subjects:
            return
        for row in self.rows:
            if not row.caught_up_by or (names is not None and row.name not in names):
                continue
            method = getattr(self.plugin._acts, row.caught_up_by)
            prefix = row.caught_up_by.upper()
            most: int = getattr(bounds, f"{prefix}_REQUEST_SUBJECTS_COUNT").most
            size: int = getattr(bounds, f"{prefix}_REQUEST_PAGE_SIZE_RANGE").most
            for start in range(0, len(self.subjects), most):
                subjects = [
                    SubjectRef(entity_id=entity)
                    for entity in self.subjects[start : start + most]
                ]
                cursor = ""
                while True:
                    page = await method(
                        subjects=subjects,
                        sources=ops.SourceChoice(side_by_side=True),
                        page_size=size,
                        cursor=cursor,
                    )
                    for record in getattr(page, row.records):
                        message = row.message()
                        getattr(message, row.within).CopyFrom(record)
                        await self.hand(row, message, caught_up=True)
                    cursor = page.next_cursor
                    if not cursor:
                        break


class _InFull(_Latest):
    """The rows heard in full (contract v19: the lake's trades), and the
    watermark last seen of each: per dataset, the sequence of the last row
    handed on."""

    def __init__(
        self,
        plugin: Plugin,
        rows: list[ConflatedRow],
        handlers: Mapping[str, Handler],
        subjects: tuple[str, ...],
    ) -> None:
        super().__init__(plugin, rows, handlers, subjects)
        self.seen: dict[str, dict[str, int]] = {row.name: {} for row in rows}

    async def hand(
        self, row: ConflatedRow, message: Any, *, caught_up: bool, meta: Any = None
    ) -> None:
        """One row handed on, unless it was already: a row read after a loss
        may be delivered too."""
        observation = getattr(message, row.within).meta
        seen = self.seen[row.name]
        dataset = observation.source.dataset
        if observation.sequence:
            if observation.sequence <= seen.get(dataset, 0):
                return
            seen[dataset] = observation.sequence
        await self._give(row, message, observation, caught_up=caught_up, meta=meta)

    async def read(self, names: set[str] | None = None) -> None:
        """Each row's records after the watermark last seen, for the subjects
        named, every dataset side by side: after a loss or a broken stream.
        All of them are read before any is handed on, in each dataset's
        order, so the watermark moves only forward."""
        if not self.subjects:
            return
        for row in self.rows:
            seen = self.seen[row.name]
            if not seen or (names is not None and row.name not in names):
                continue
            method = getattr(self.plugin._acts, row.caught_up_by)
            prefix = row.caught_up_by.upper()
            most: int = getattr(bounds, f"{prefix}_REQUEST_SUBJECTS_COUNT").most
            size: int = getattr(bounds, f"{prefix}_REQUEST_PAGE_SIZE_RANGE").most
            after = ops.Watermark(
                partitions=[
                    ops.PartitionSequence(partition=dataset, sequence=sequence)
                    for dataset, sequence in sorted(seen.items())
                ]
            )
            records: list[Any] = []
            for start in range(0, len(self.subjects), most):
                subjects = [
                    SubjectRef(entity_id=entity)
                    for entity in self.subjects[start : start + most]
                ]
                cursor = ""
                while True:
                    page = await method(
                        subjects=subjects,
                        sources=ops.SourceChoice(side_by_side=True),
                        after_watermark=after,
                        page_size=size,
                        cursor=cursor,
                    )
                    records.extend(getattr(page, row.records))
                    cursor = page.next_cursor
                    if not cursor:
                        break
            records.sort(key=lambda record: (record.meta.source.dataset, record.meta.sequence))
            for record in records:
                message = row.message()
                getattr(message, row.within).CopyFrom(record)
                await self.hand(row, message, caught_up=True)


class _Sequenced:
    """The rows heard as reference data caught up by sequence (contract v24:
    an instrument replaced), and the last sequence handed on of each."""

    def __init__(
        self, plugin: Plugin, rows: list[SequencedRow], handlers: Mapping[str, Handler]
    ) -> None:
        self.plugin = plugin
        self.rows = rows
        self.handlers = handlers
        self.by_arm = {row.arm: row for row in rows}
        self.seen: dict[str, int] = {row.name: 0 for row in rows}

    async def _give(
        self, row: SequencedRow, message: Any, *, caught_up: bool, meta: Any = None
    ) -> None:
        given = type(message)()
        given.CopyFrom(message)
        await _handing(
            self.handlers[row.name],
            Heard(
                row=row.name,
                message=given,
                caught_up=caught_up,
                own=bool(meta.own) if meta is not None else False,
                message_id=meta.message_id if meta is not None else "",
                correlation_id=meta.correlation_id if meta is not None else "",
                causation_id=meta.causation_id if meta is not None else "",
                published_at_ns=meta.published_at_ns if meta is not None else 0,
            ),
        )

    async def hand(
        self, row: SequencedRow, message: Any, *, caught_up: bool, meta: Any = None
    ) -> None:
        """One handed on, unless one at or after its sequence was: a
        replacement read after a loss may be delivered too. One recorded
        before v24 carries no sequence, and is handed on as heard."""
        sequence = int(message.sequence)
        if sequence:
            if sequence <= self.seen[row.name]:
                return
            self.seen[row.name] = sequence
        await self._give(row, message, caught_up=caught_up, meta=meta)

    async def delivered(self, delivery: ops.Delivery) -> None:
        which = delivery.WhichOneof("item")
        row = self.by_arm.get(which or "")
        if row is not None:
            await self.hand(
                row, getattr(delivery, row.arm), caught_up=False, meta=delivery.meta
            )

    async def read(self, names: set[str] | None = None, *, handing: bool = True) -> None:
        """Each row's records after the last sequence handed on, in sequence,
        read until a read answers none: the plugin's start (after 0), a
        loss, a broken stream. Not handing (a start without seeding), the
        sequence is moved to where the store is, nothing handed on."""
        for row in self.rows:
            if names is not None and row.name not in names:
                continue
            method = getattr(self.plugin._acts, row.caught_up_by)
            after = self.seen[row.name]
            while True:
                page = await method(after_sequence=after)
                records = sorted(getattr(page, row.records), key=lambda held: held.sequence)
                for record in records:
                    message = row.message()
                    message.CopyFrom(record)
                    if handing:
                        await self.hand(row, message, caught_up=True)
                    else:
                        self.seen[row.name] = max(self.seen[row.name], int(record.sequence))
                if not records or int(page.sequence) <= after:
                    break
                after = int(page.sequence)
                if not handing:
                    self.seen[row.name] = max(self.seen[row.name], after)


async def follow(
    plugin: Plugin,
    handlers: Mapping[str, Handler | None],
    *,
    seed: bool | Collection[str],
    subjects: Sequence[str] | Callable[[], Sequence[str]] = (),
    reopen: asyncio.Event | None = None,
    _opened: Callable[[], None] | None = None,
) -> None:
    """Hear the rows given a handler until cancelled: the one stream every
    role class registered on the plugin hears through (SDK 0.35).

    `seed` is whether, or for which rows, what the store holds is handed on
    at the start. `subjects` are the lake's subjects the stream names, or
    what answers them, read again each time the stream opens; setting
    `reopen` opens it again at once, catching up as after a broken stream
    (`Role.hear_again()`). A reopened stream catches up what was handed
    on before by sequence, and reads the lake's latest again only of the
    rows `seed` names (SDK 0.35.1)."""
    given = {name: handler for name, handler in handlers.items() if handler is not None}
    rows = [row for row in DELIVERED if row.name in given]
    latest_rows = [row for row in CONFLATED if row.name in given]
    full_rows = [row for row in UNCONFLATED if row.name in given]
    sequenced_rows = [row for row in SEQUENCED if row.name in given]
    if not rows and not latest_rows and not full_rows and not sequenced_rows:
        raise ValueError("follow() names no row to hear: give a handler for at least one")
    seeded = set(given) if seed is True else set() if seed is False else set(seed)

    def named() -> tuple[str, ...]:
        said = subjects() if callable(subjects) else subjects
        if isinstance(said, str):
            raise TypeError("subjects is a sequence of entity IDs, not one string")
        wanted = tuple(dict.fromkeys(said))
        if not bounds.RECEIVE_REQUEST_SUBJECTS_COUNT.admits(len(wanted)):
            most = bounds.RECEIVE_REQUEST_SUBJECTS_COUNT.most
            raise ValueError(f"subjects names {len(wanted)}; at most {most}")
        return wanted

    wanted = named()
    follower = _Follower(plugin, rows, given)
    latest = _Latest(plugin, latest_rows, given, wanted)
    full = _InFull(plugin, full_rows, given, wanted)
    sequenced = _Sequenced(plugin, sequenced_rows, given)
    # One listing of the datasets, shared: each is learned once.
    full.datasets, full.asked = latest.datasets, latest.asked
    watching = asyncio.create_task(_watch_scope(plugin, follower)) if rows else None
    started = opened = False
    wait = RETRY_SECONDS
    quiet = QUIET_SECONDS
    # Each read the stream catches up by is given READ_SECONDS (SDK 0.36.0);
    # a handler's own acts are not (`_handing`).
    deadline = READ_DEADLINE.set(READ_SECONDS)

    def watched() -> bool:
        """Whether silence on the stream says something: it names the lake's
        rows for subjects, or carries a view."""
        views = getattr(plugin, "_views_kept", None)
        return bool((latest_rows or full_rows) and wanted) or bool(
            views is not None and views.by_id
        )

    try:
        while True:
            if opened:
                # The subjects as they stand now, read again on every open.
                latest.subjects = full.subjects = wanted = named()
            opened = True
            reopening = silent = False
            pending: asyncio.Future[Any] | None = None
            call = plugin._operations().Receive(
                ops.ReceiveRequest(
                    rows=[
                        *(row.name for row in rows),
                        *(row.name for row in latest_rows),
                        *(row.name for row in full_rows),
                        *(row.name for row in sequenced_rows),
                    ],
                    subjects=list(wanted),
                )
            )
            asked_again = (
                asyncio.create_task(_cancel_when(reopen, call)) if reopen is not None else None
            )
            try:
                # Answered once the sidecar has subscribed, so nothing changed
                # after the read below is missed by the stream.
                await call.initial_metadata()
                # A refusal comes with the headers; its status may reach the
                # call a moment after them. Reading a refused call raises it.
                for _tick in range(REFUSAL_WAIT_TICKS):
                    if call.done():
                        async for _refused in call:
                            pass
                        break
                    await asyncio.sleep(REFUSAL_WAIT_SECONDS / REFUSAL_WAIT_TICKS)
                if _opened is not None:
                    _opened()
                again = started
                async with follower.lock:
                    if not started:
                        token = seeding.set(True)
                        try:
                            await follower.seed(handing=seeded)
                            seeded_latest = {row.name for row in latest_rows} & seeded
                            if seeded_latest:
                                await latest.read(seeded_latest)
                            for row in sequenced_rows:
                                await sequenced.read({row.name}, handing=row.name in seeded)
                        finally:
                            seeding.reset(token)
                        started = True
                    else:
                        await follower.catch_up_all()
                        # The latest read again only of the rows seeded, and
                        # handed only to a class that seeds (SDK 0.35.1): a
                        # read of the lake is itself a want, which a row not
                        # seeded never made.
                        seeded_latest = {row.name for row in latest_rows} & seeded
                        if seeded_latest:
                            token = seeding.set(True)
                            try:
                                await latest.read(seeded_latest)
                            finally:
                                seeding.reset(token)
                        await full.read()
                        await sequenced.read()
                views = getattr(plugin, "_views_kept", None)
                if again and views is not None:
                    # Subscriptions opened on this stream before it broke
                    # were dropped with it (contract v28, amended 2026-10-30).
                    await views.reopened()
                wait = RETRY_SECONDS
                while True:
                    if pending is None:
                        pending = asyncio.ensure_future(call.read())
                    done, _ = await asyncio.wait(
                        {pending}, timeout=quiet if watched() else None
                    )
                    if not done:
                        # Open, and silent past what the rows it names say
                        # of their source: its far end may have restarted
                        # without breaking it (SDK 0.36.0). Opened again,
                        # caught up as after a break.
                        silent = True
                        break
                    delivery, pending = pending.result(), None
                    if delivery is _EOF:
                        break
                    quiet = QUIET_SECONDS
                    views = getattr(plugin, "_views_kept", None)
                    if views is not None and (
                        delivery.meta.subscription_ids or delivery.WhichOneof("item") == "lost"
                    ):
                        # A view's delivery, on whichever stream its
                        # subscription opened (contract v28, amended
                        # 2026-10-30): the views keep their copies.
                        await views.delivered(delivery)
                        if delivery.meta.row and delivery.meta.row not in given:
                            continue
                    async with follower.lock:
                        which = delivery.WhichOneof("item")
                        if which in latest.by_arm:
                            await latest.delivered(delivery)
                            continue
                        if which in full.by_arm:
                            await full.delivered(delivery)
                            continue
                        if which in sequenced.by_arm:
                            await sequenced.delivered(delivery)
                            continue
                        await follower.delivered(delivery)
                        if which == "lost":
                            named_rows = set(delivery.lost.rows)
                            await latest.read(named_rows or None)
                            await full.read(named_rows or None)
                            await sequenced.read(named_rows or None)
                if silent:
                    _log.warning(
                        "the delivery stream heard nothing for %g s; opening it again", quiet
                    )
                    quiet = min(quiet * 2, QUIET_MOST_SECONDS)
                else:
                    _log.warning("the delivery stream ended; opening it again")
            except asyncio.CancelledError:
                if not _asked_again(reopen):
                    raise
                reopening = True
            except grpc.aio.AioRpcError as failed:
                if _asked_again(reopen):
                    reopening = True
                elif failed.code() is grpc.StatusCode.PERMISSION_DENIED:
                    raise NotGranted("Receive", failed.details() or "") from failed
                elif failed.code() not in _BROKEN:
                    raise
                else:
                    _log.warning(
                        "the delivery stream broke (%s); opening it again", failed.code()
                    )
            except CallFailed as failed:
                if failed.kind not in ("no handler", "timeout", "handler error"):
                    raise
                _log.warning("a read to catch up failed (%s); trying again", failed)
            finally:
                if pending is not None:
                    pending.cancel()
                call.cancel()
                if asked_again is not None:
                    asked_again.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await asked_again
            if reopening and reopen is not None:
                reopen.clear()
                _log.info("opening the delivery stream again: its subjects changed")
                continue
            if silent:
                continue
            await asyncio.sleep(wait)
            wait = min(wait * 2, RETRY_MOST_SECONDS)
    finally:
        READ_DEADLINE.reset(deadline)
        if watching is not None:
            watching.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await watching


async def _cancel_when(reopen: asyncio.Event, call: Any) -> None:
    """The stream's call cancelled once a role class asks it opened again."""
    await reopen.wait()
    call.cancel()


def _asked_again(reopen: asyncio.Event | None) -> bool:
    """Whether the stream ended because it was asked to open again, rather
    than because the plugin is stopping."""
    if reopen is None or not reopen.is_set():
        return False
    task = asyncio.current_task()
    return task is None or task.cancelling() == 0


async def _watch_scope(plugin: Plugin, follower: _Follower) -> None:
    """Read an account afresh when it enters the read scope, and forget one
    that leaves it (W4.3, W4.11)."""
    held: frozenset[str] | None = None
    with contextlib.suppress(grpc.aio.AioRpcError):
        async for scope in plugin.account_scope():
            if held is not None:
                entered, left = scope.read - held, held - scope.read
                async with follower.lock:
                    follower.forget(set(left))
                    for account in sorted(entered):
                        # A row naming no account is not cut by the scope:
                        # an account entering it changes nothing to read.
                        for row in follower.rows:
                            if row.account_param:
                                await follower.catch_up(row, account)
            held = scope.read
