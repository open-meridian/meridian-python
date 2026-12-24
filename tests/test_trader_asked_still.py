"""Nothing is sent that the desk no longer asks for: a change asked for before
the send, one a later request took the place of, and one asked for while the
`Trader` starts."""

from __future__ import annotations

from typing import Any

import pytest

from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles.connectivity import testing
from test_trader_replaces import PLC, REJECTED, UNSUPPORTED, Desk, run
from test_trader_sequences import REPLACE

CANCEL = ops.PLACEMENT_CHANGE_KIND_CANCEL
CANCELLED = ops.PLACEMENT_EVENT_CANCELLED
STOP = ops.TRADING_INSTRUCTION_VALUE_STOP
PAUSE = ops.TRADING_INSTRUCTION_VALUE_PAUSE


async def _instructed(desk: Desk, value: Any) -> None:
    """The account's trading instruction set, or lifted where None."""
    desk.book.instructions[2:] = []
    if value is not None:
        desk.book.instructions.append(
            ops.TradingInstruction(
                target=ops.TradingInstructionTarget(account_id=testing.ACCOUNT),
                value=value,
                entry=ops.EntryMeta(entry_id="ENT-stop-1"),
            )
        )
    desk.book.trader.instructions.clear()
    await desk.book.trader._read_instructions()


def _asks(desk: Desk, kind: Any, crq: str, **change: Any) -> ops.Placement:
    """A change in the book, not heard yet."""
    held = desk.book.of(PLC)
    held.CopyFrom(testing.asking(held, kind, crq, **change))
    heard = ops.Placement()
    heard.CopyFrom(held)
    return heard


def _places(desk: Desk) -> list[Any]:
    return [asked for asked in desk.venue.asked if asked[0] == "place"]


def _opened(desk: Desk) -> ops.Placement:
    """The placement in the book as opened, not heard yet."""
    held = desk.book.placement(PLC)
    order = testing.order_of(held)
    del order.placements[:]
    desk.book.orders.append(order)
    first = ops.Placement()
    first.CopyFrom(desk.book.placement_opened(order, held))
    return first


# ── Asked for before the send ─────────────────────────────────────────────


@pytest.mark.parametrize("restarts", [False, True])
@pytest.mark.parametrize("value", [STOP, PAUSE], ids=["a stop", "a pause"])
def test_a_held_placement_whose_cancel_is_asked_for_is_never_sent(
    value: Any, restarts: bool
) -> None:
    desk = Desk()

    async def steps() -> None:
        await desk.book.trader.start()
        await _instructed(desk, value)
        await desk.places()
        assert PLC in desk.book.trader.held
        heard = _asks(desk, CANCEL, "CRQ-1")
        if restarts:
            await desk.restarts()
        else:
            await desk.book.hear(heard)
        await _instructed(desk, None)
        await desk.poll(2)

    run(steps())
    assert not _places(desk) and len(desk.told(CANCELLED)) == 1
    assert not desk.book.trader.held and not desk.book.pending_changes(PLC)
    assert not desk.book.trader.shown.error
    assert "never sent" in str(desk.venue.kept)


def test_a_held_placement_whose_replace_alone_is_asked_for_is_rejected_unsent() -> None:
    desk = Desk()

    async def steps() -> None:
        await desk.book.trader.start()
        await _instructed(desk, STOP)
        await desk.places()
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-1", quantity=testing.decimal("4")))
        await _instructed(desk, None)
        await desk.poll(2)

    run(steps())
    (told,) = desk.told(REJECTED)
    assert told.rejection_reason == UNSUPPORTED and not _places(desk)
    assert "place it again" in str(desk.venue.kept)


def test_a_cancel_the_read_before_the_send_shows_keeps_the_placement_unsent() -> None:
    desk = Desk()

    async def steps() -> None:
        await desk.book.trader.start()
        first = _opened(desk)
        _asks(desk, CANCEL, "CRQ-1")
        await desk.book.hear(first)

    run(steps())
    assert not _places(desk) and len(desk.told(CANCELLED)) == 1


def test_a_cancel_heard_while_the_placement_is_read_for_its_send_keeps_it_unsent() -> None:
    desk = Desk()

    async def steps() -> None:
        trader = desk.book.trader
        accounts = desk.venue.accounts

        async def meanwhile() -> Any:
            desk.venue.accounts = accounts  # type: ignore[method-assign]
            await desk.book.hear(_asks(desk, CANCEL, "CRQ-1"))
            return await accounts()

        await trader.start()
        desk.venue.accounts = meanwhile  # type: ignore[method-assign]
        await desk.book.hear(_opened(desk))
        await desk.poll()

    run(steps())
    assert not _places(desk) and len(desk.told(CANCELLED)) == 1


@pytest.mark.parametrize("raises", [False, True], ids=["no key", "raising"])
def test_a_cancel_of_a_placement_unsent_waits_for_its_raw_record(raises: bool) -> None:
    desk = Desk()
    keep = desk.venue.keep

    def kept(name: str, record: Any) -> str:
        if raises:
            raise OSError("no space left")
        return ""

    async def steps() -> None:
        await desk.book.trader.start()
        await _instructed(desk, STOP)
        await desk.places()
        desk.venue.keep = kept  # type: ignore[method-assign]
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-1"))
        await _instructed(desk, None)
        assert not desk.told(CANCELLED) and PLC in desk.book.trader.shown.error
        desk.venue.keep = keep  # type: ignore[method-assign]
        await desk.poll()

    run(steps())
    assert not _places(desk) and len(desk.told(CANCELLED)) == 1
    assert not desk.book.trader.shown.error
