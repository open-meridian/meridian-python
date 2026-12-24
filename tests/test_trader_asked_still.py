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


def test_a_held_placement_not_read_is_named_no_more_once_held_again() -> None:
    desk = Desk()

    async def steps() -> None:
        await desk.book.trader.start()
        await _instructed(desk, STOP)
        await desk.places()
        await desk.poll(2)
        await _instructed(desk, None)
        desk.book.failing["ListOrders"] = ["timed out"] * 9
        await desk.poll()
        assert PLC in desk.book.trader.shown.error
        await _instructed(desk, STOP)
        desk.book.failing.clear()
        await desk.poll()

    run(steps())
    assert PLC in desk.book.trader.held and not desk.book.trader.shown.error


# ── A replace a later request took the place of ───────────────────────────


@pytest.mark.parametrize("later", [REPLACE, CANCEL], ids=["replace", "cancel"])
def test_a_replace_before_one_the_venue_refused_is_never_sent(later: Any) -> None:
    """Replace 1 waits for a listing; the later request goes first and is
    refused. The book closes the later one alone."""
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.unread = 1
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-1", quantity=testing.decimal("20")))
        assert not desk.sent
        change = {"quantity": testing.decimal("5")} if later == REPLACE else {}
        desk.venue.fails["replace" if later == REPLACE else "cancel"] = ["refused"]
        await desk.book.hear(_asks(desk, later, "CRQ-2", **change))
        await desk.poll()
        assert [r.change_request_id for r in desk.book.pending_changes(PLC)] == ["CRQ-1"]
        assert "CRQ-1" in desk.book.trader.shown.error
        await desk.restarts()
        await desk.poll(3)
        assert "CRQ-1" in desk.book.trader.shown.error

    run(steps())
    assert [q for _, q in desk.sent] == ([5] if later == REPLACE else [])
    assert desk.most() == 10


def test_a_replace_asked_for_after_one_refused_is_sent_and_the_older_is_not() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.unread = 1
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-1", quantity=testing.decimal("20")))
        desk.venue.fails["replace"] = ["refused"]
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-2", quantity=testing.decimal("5")))
        await desk.restarts()
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-3", quantity=testing.decimal("6")))
        await desk.poll()

    run(steps())
    assert [q for _, q in desk.sent] == [5, 6] and desk.most() == 6
    assert not desk.book.pending_changes(PLC) and not desk.book.trader.shown.error


@pytest.mark.parametrize("later", [REPLACE, CANCEL], ids=["replace", "cancel"])
def test_a_replace_is_not_sent_once_a_change_is_heard_while_the_orders_are_listed(
    later: Any,
) -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        orders = desk.venue.orders
        change = {"quantity": testing.decimal("5")} if later == REPLACE else {}

        async def meanwhile(code: str) -> Any:
            desk.venue.orders = orders  # type: ignore[method-assign]
            await desk.book.hear(_asks(desk, later, "CRQ-2", **change))
            return await orders(code)

        desk.venue.orders = meanwhile  # type: ignore[method-assign]
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-1", quantity=testing.decimal("20")))
        assert not desk.sent
        await desk.poll(2)

    run(steps())
    assert [q for _, q in desk.sent] == ([5] if later == REPLACE else [])
    assert len(_cancels(desk)) == (later == CANCEL)
    assert not desk.book.pending_changes(PLC)


@pytest.mark.parametrize("carries", [False, True], ids=["dropped", "asked again"])
def test_a_quantity_waiting_that_the_replace_after_it_leaves_out_is_named(
    carries: bool,
) -> None:
    """The later replace goes alone, and the book closes both with its report."""
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.unread = 1
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-1", quantity=testing.decimal("5")))
        assert not desk.sent
        change: dict[str, Any] = {"quantity": testing.decimal("5")} if carries else {}
        change["limit_price"] = testing.money("231")
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-2", **change))
        await desk.poll(2)

    run(steps())
    assert [q for _, q in desk.sent] == [5 if carries else 10]
    assert not desk.book.pending_changes(PLC)
    assert ("CRQ-1" in desk.book.trader.shown.error) is not carries


# ── A cancel refused in the place of the replace before it ────────────────


async def _loses_a_cancel(desk: Desk) -> None:
    """The venue refuses a replace, and a cancel is asked for before the book
    has that: the refusal closes the last change open, the cancel."""
    await desk.places()
    asks = desk.venue.replace

    async def meanwhile(*args: Any) -> Any:
        desk.venue.replace = asks  # type: ignore[method-assign]
        _asks(desk, CANCEL, "CRQ-2")
        return await asks(*args)

    desk.venue.replace = meanwhile  # type: ignore[method-assign]
    desk.venue.fails["replace"] = ["refused"]
    await desk.book.hear(_asks(desk, REPLACE, "CRQ-1", quantity=testing.decimal("5")))
    outcomes = [r.outcome for r in desk.book.of(PLC).change_requests]
    assert outcomes == [ops.CHANGE_REQUEST_OUTCOME_PENDING, ops.CHANGE_REQUEST_OUTCOME_REJECTED]
    assert not _cancels(desk)


def _cancels(desk: Desk) -> list[Any]:
    return [asked for asked in desk.venue.asked if asked[0] == "cancel"]


def test_a_cancel_refused_in_the_place_of_a_replace_is_sent() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await _loses_a_cancel(desk)
        await desk.poll(3)

    run(steps())
    assert len(_cancels(desk)) == 1 and len(desk.told(CANCELLED)) == 1
    assert not desk.book.trader.shown.error


def test_a_cancel_refused_so_is_not_sent_once_another_change_is_asked_for() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await _loses_a_cancel(desk)
        _asks(desk, REPLACE, "CRQ-3", quantity=testing.decimal("6"))
        await desk.poll(3)

    run(steps())
    assert not _cancels(desk) and desk.most() == 6


def test_a_cancel_refused_so_is_sent_no_more_once_a_change_is_heard_in_a_poll() -> None:
    """The change is heard while the venue's orders are read, after what was
    heard before was taken up."""
    desk = Desk("total")

    async def steps() -> None:
        await _loses_a_cancel(desk)
        desk.venue.fails["cancel"] = ["unanswered"] * 9
        await desk.poll()
        before, orders = len(_cancels(desk)), desk.venue.orders

        async def meanwhile(code: str) -> Any:
            desk.venue.orders = orders  # type: ignore[method-assign]
            await desk.book.hear(_asks(desk, REPLACE, "CRQ-3", limit_price=testing.money("7")))
            return await orders(code)

        desk.venue.orders = meanwhile  # type: ignore[method-assign]
        await desk.poll()
        assert len(_cancels(desk)) == before

    run(steps())


def test_a_cancel_refused_so_before_a_start_is_named_and_not_sent() -> None:
    """The book shows the same where the venue refused the cancel itself."""
    desk = Desk("total")

    async def steps() -> None:
        await _loses_a_cancel(desk)
        await desk.restarts()
        await desk.poll(3)
        assert "CRQ-2 reads refused" in desk.book.trader.shown.error
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-3"))
        await desk.poll(2)

    run(steps())
    assert len(_cancels(desk)) == 1 and not desk.book.trader.shown.error


def test_a_cancel_the_venue_refused_is_not_sent_again() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.unread = 1
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-1", quantity=testing.decimal("5")))
        desk.venue.fails["cancel"] = ["refused"]
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-2"))
        await desk.poll(3)

    run(steps())
    assert len(_cancels(desk)) == 1 and "reads refused" not in desk.book.trader.shown.error


def test_a_cancel_sent_so_is_asked_no_more_once_another_change_is_asked_for() -> None:
    """Its reply lost, it is asked again at each poll, until a replace asked
    for after it is heard, though that waits. And the venue's late refusal of
    it closes nothing in the book: its request is closed there already."""
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await _loses_a_cancel(desk)
        desk.venue.fails["cancel"] = ["unanswered"] * 9
        await desk.poll()
        asked = len(_cancels(desk))
        assert asked
        desk.venue.unread = 5
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-3", quantity=testing.decimal("6")))
        assert not desk.told(ops.PLACEMENT_EVENT_REPLACED)
        await desk.poll()
        assert not desk.told(ops.PLACEMENT_EVENT_REPLACED)
        assert len(_cancels(desk)) == asked
        await desk.poll(3)
        assert len(_cancels(desk)) == asked
        assert not desk.book.pending_changes(PLC)
        await desk.book.trader.on_update(
            "order_cancel_rejected", desk.venue.held["1"], None, "raw-1"
        )
        await desk.poll()

    run(steps())
    assert desk.book.of(PLC).status.state == ops.PLACEMENT_STATE_WORKING
    assert desk.most() == 6


# ── Asked for while the Trader starts ─────────────────────────────────────


def test_a_change_asked_for_between_two_pages_of_a_starts_read_is_acted_on() -> None:
    """Each page's watermark is where the book stood at that page's read."""
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        book, whole = desk.book, desk.book.recorder._answers["ListOrders"]
        book.restarted()
        book.trader.started.clear()
        seen: list[int] = []

        def paged(asked: Any) -> Any:
            """The orders, then a page of nothing; the book moves between."""
            if asked.cursor:
                _asks(desk, CANCEL, "CRQ-1")
                listed = ops.ListOrdersResult()
                at = [("book", 8), ("other", 3)]
            else:
                listed = whole(asked)
                listed.next_cursor = "2"
                at = [("book", 7)]
            del listed.watermark.partitions[:]
            for partition, sequence in at:
                listed.watermark.partitions.add(partition=partition, sequence=sequence)
            return listed

        def since(asked: Any) -> Any:
            """What changed since; nothing where read from past the change."""
            at = {p.partition: p.sequence for p in asked.since.partitions}
            seen.append(at.get("book", 0))
            return whole(asked) if at.get("book", 0) < 8 else ops.ListOrdersResult()

        book.recorder.answer("ListOrders", paged)
        await book.trader.start()
        book.trader.started.set()
        assert {p.partition for p in book.trader.watermark.partitions} == {"book"}
        book.recorder.answer("ListOrders", since)
        await desk.poll()
        assert seen[0] == 7

    run(steps())
    assert ("cancel", "1") in desk.venue.asked
