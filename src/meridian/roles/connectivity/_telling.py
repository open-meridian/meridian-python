"""What the `Trader` tells the book of its placements: one list a placement,
in order, and the one way anything is told.

A fact takes its place in the list before the venue is asked for what it
says, so what the venue does meanwhile is told after it; the place is given
up where there is nothing to say. Facts are sent in turn, each as one act
under one key, again at each poll until the book answers: a failure, or an
answer that keeps the fact unplaced, settles nothing. What must be done only
once the book has a fact, such as noting it said, is done then (`then`).

One the book will never record is dropped and named. One it refuses with
another code holds what follows it, and is named, until an end is waiting
behind it: refused `REFUSED_MOST` times then, it is dropped and named, so a
refusal never keeps an order's end from the book. A failure with no code --
a book whose database failed a moment, an account not in scope yet -- is no
answer, however often it comes: it is never counted.

A fill or bust is not in these lists and is never dropped on a count: the
`Trader` keeps it (`Worked.pending`), and its order's end waits for it,
however often the book refuses it. An end told first would free in the book
the quantity the venue filled, to be placed again."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from ...errors import CallFailed, CommandRefused
from ...plugin.v1 import operations_pb2 as ops
from ...v1 import sidecar_pb2

log = logging.getLogger("meridian.roles.connectivity")

#: How many times the book refuses a fact while an order's end waits for it.
REFUSED_MOST = 10
_ENDS = (
    ops.PLACEMENT_EVENT_CANCELLED,
    ops.PLACEMENT_EVENT_EXPIRED,
    ops.PLACEMENT_EVENT_REJECTED,
)


def said(failed: BaseException) -> str:
    """A failure in words, its type where it has none; a refusal with its
    code."""
    if isinstance(failed, CommandRefused):
        return f"{failed} ({failed.reason_name})"
    return str(failed) or type(failed).__name__


def _never(failed: Exception) -> bool:
    """Whether an act on a placement will never be recorded: malformed, or
    refused for its key or for the state the placement is in."""
    if isinstance(failed, CommandRefused):
        return failed.reason in (
            sidecar_pb2.REFUSAL_REASON_IDEMPOTENCY_CONFLICT,
            sidecar_pb2.REFUSAL_REASON_ORDER_STATE,
        )
    return isinstance(failed, CallFailed) and failed.kind == "invalid"


def _refused(failed: Exception) -> bool:
    """Whether the book answered with a refusal, by its code or as malformed,
    and not one that asks to be tried again later. Any other failure is no
    answer."""
    if isinstance(failed, CommandRefused):
        return not failed.retryable
    return _never(failed)


@dataclass(eq=False)
class Fact:
    """One fact's place in a placement's list: the act that tells it and what
    it is told with, None while the venue is still being asked."""

    placement_id: str
    act: str = ""
    asked: dict[str, Any] | None = None
    then: Callable[[], None] | None = None
    #: The request this one answers: with that gone, there is nothing to say.
    answers: Fact | None = None
    gone: bool = False
    refusals: int = 0
    tried: bool = False

    @property
    def ends(self) -> bool:
        return (
            self.act == "report_placement"
            and self.asked is not None
            and self.asked["event"] in _ENDS
            and self.answers is None
        )


class Telling:
    """The lists, by placement."""

    def __init__(self, send: Callable[[str, dict[str, Any]], Awaitable[Any]]) -> None:
        #: Does an act: raises what the client does.
        self._send = send
        self.waiting: dict[str, list[Fact]] = {}
        #: Why the first of a placement's is not answered, by placement.
        self.why: dict[str, str] = {}
        #: The last fact the book refused for good, by placement.
        self.dropped: dict[str, str] = {}
        self._sending: set[str] = set()

    def clear(self) -> None:
        self.waiting.clear()
        self.why.clear()
        self.dropped.clear()

    def place(self, placement_id: str) -> Fact:
        """A fact's place, before what it says is known."""
        fact = Fact(placement_id)
        self.waiting.setdefault(placement_id, []).append(fact)
        return fact

    def give_up(self, fact: Fact) -> None:
        """There is nothing to say, or it will never be recorded."""
        fact.gone = True
        waiting = self.waiting.get(fact.placement_id, [])
        if fact in waiting:
            waiting.remove(fact)
        if not waiting:
            self.waiting.pop(fact.placement_id, None)
            self.why.pop(fact.placement_id, None)

    async def tell_again(self) -> None:
        """Each placement's facts not answered, sent again in turn."""
        for placement_id in list(self.waiting):
            await self.tell(placement_id)

    async def tell_new(self) -> None:
        """The facts not sent yet, of the placements whose turn it is."""
        for placement_id, waiting in list(self.waiting.items()):
            if waiting and not waiting[0].tried:
                await self.tell(placement_id)

    async def tell(self, placement_id: str) -> None:
        """A placement's facts sent in turn, to the first not answered. Only
        one sends at a time: a second caller leaves its fact to the first."""
        if placement_id in self._sending:
            return
        self._sending.add(placement_id)
        try:
            while waiting := self.waiting.get(placement_id):
                fact = waiting[0]
                if fact.asked is None:
                    return
                if fact.answers is not None and fact.answers.gone:
                    self.give_up(fact)
                    continue
                if not await self._answered(fact, fact.asked, waiting):
                    return
        finally:
            self._sending.discard(placement_id)

    async def _answered(self, fact: Fact, asked: dict[str, Any], waiting: list[Fact]) -> bool:
        """A fact sent: whether the next is to be."""
        named, fact.tried = fact.placement_id, True
        try:
            done = await self._send(fact.act, asked)
        except Exception as failed:
            fact.refusals += _refused(failed)
            ends = any(each.ends for each in waiting[1:])
            if _never(failed) or (ends and fact.refusals >= REFUSED_MOST):
                self.dropped[named] = f"the book will not record {fact.act}: {said(failed)}"
                log.warning("%s: %s", named, self.dropped[named])
                self.give_up(fact)
                return True
            self.why[named] = f"{fact.act} not answered: {said(failed)}"
        else:
            if "unplaced" not in done.DESCRIPTOR.fields_by_name or not done.HasField(
                "unplaced"
            ):
                if fact.then is not None:
                    fact.then()
                self.why.pop(named, None)
                waiting.remove(fact)
                if not waiting:
                    self.waiting.pop(named, None)
                return True
            self.why[named] = f"the book keeps {fact.act} unplaced, in no account"
        log.warning("%s: %s; sent again", named, self.why[named])
        return False
