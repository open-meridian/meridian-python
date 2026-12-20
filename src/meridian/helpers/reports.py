"""A plugin's reports that a refusal for now must not stop (contract 32,
row 5; the behaviour module `refusals`).

From contract 32 a plugin's reports -- custody's sync status and external
accounts, data's and connectivity's missing instruments, connectivity's
venue catalogue -- are asks the owner records before it answers, so one
can be refused while the owner is away or handing over: refused with a
retry-after, waited out within the act's deadline (`client.refusal_wait`),
and raised once the wait would run past it. A connector's read loop must
not stop on that. `Resend` sends each report through it, keeps one refused
for now with its count, and sends it again at the loop's next pass.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Hashable
from typing import Generic, TypeVar

from ..errors import CallFailed, CommandRefused

__all__ = ["Resend"]

_Item = TypeVar("_Item", bound=Hashable)

#: What a call raises when its outcome is not known or its far end did not
#: answer: "timeout" (no answer known in its time) and "no handler" (none
#: answered). Either may be sent again later.
_FOR_NOW = frozenset({"timeout", "no handler"})


def _for_now(failed: CallFailed) -> bool:
    """Whether a report's failure clears with time: a refusal that named a
    retry-after or could not be checked (`CommandRefused.retryable`), or no
    answer known. Any other refusal is final, and the caller's to act on."""
    if isinstance(failed, CommandRefused):
        return failed.retryable
    return failed.kind in _FOR_NOW


class Resend(Generic[_Item]):
    """A report sent through `send`, each `report` once: one refused for now
    is held, counted in `refused_count`, and sent again at `next_pass`; the
    report after it is sent as if nothing had happened. A refusal that is
    final (invalid, not granted, refused for good) is raised as before.

    A report is held once however often it is refused, keyed by its item,
    so a loop reporting the same missing instrument on every pass holds it
    once. Plain data: no task, no clock, nothing kept outside the process.

        missing = Resend(lambda code: role.report_missing_instrument(code=code, ...))
        for row in rows:
            ...
            await missing.report(row.code)
        await missing.next_pass()  # each pass, before or after its reads
    """

    def __init__(self, send: Callable[[_Item], Awaitable[object]]) -> None:
        self._send = send
        self._held: dict[_Item, None] = {}
        #: How many times a report was refused for now, since this began.
        self.refused_count = 0

    async def report(self, item: _Item) -> bool:
        """Sends `item`'s report: True once sent, False where it was refused
        for now and is held for the next pass."""
        try:
            await self._send(item)
        except CallFailed as failed:
            if not _for_now(failed):
                raise
            self.refused_count += 1
            self._held[item] = None
            return False
        self._held.pop(item, None)
        return True

    async def next_pass(self) -> tuple[_Item, ...]:
        """Sends again every report held, in the order first refused, and
        answers those sent; one refused again is held again."""
        held, self._held = tuple(self._held), {}
        return tuple([item for item in held if await self.report(item)])
