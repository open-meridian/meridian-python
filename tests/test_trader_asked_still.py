"""Nothing is sent that the desk no longer asks for: a change asked for before
the send, one a later request took the place of, and one asked for while the
`Trader` starts."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest

from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles.connectivity import testing
from test_trader_replaces import PLC, REJECTED, UNSUPPORTED, Desk, run
from trader_book import REPLACE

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


def _cancels(desk: Desk) -> list[Any]:
    return [asked for asked in desk.venue.asked if asked[0] == "cancel"]


def test_a_cancel_closed_by_a_replaces_refusal_is_sent_once_asked_for_again() -> None:
    """The book closes the last change open with a refusal, whichever the venue
    refused: a cancel not heard yet reads refused, and is not sent."""
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        asks = desk.venue.replace

        async def meanwhile(*args: Any) -> Any:
            _asks(desk, CANCEL, "CRQ-2")
            return await asks(*args)

        desk.venue.replace = meanwhile  # type: ignore[assignment, method-assign]
        desk.venue.fails["replace"] = ["refused"]
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-1", quantity=testing.decimal("5")))
        assert [r.change_request_id for r in desk.book.pending_changes(PLC)] == ["CRQ-1"]
        await desk.poll(2)
        assert not _cancels(desk) and "CRQ-1" in desk.book.trader.shown.error
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-3"))
        await desk.poll()

    run(steps())
    assert len(_cancels(desk)) == 1 and len(desk.told(CANCELLED)) == 1
    assert not desk.book.trader.shown.error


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


# ── A cancel the venue took, of an order filled and then cut ───────────────


async def _filled_then_cut(desk: Desk, booked: bool) -> None:
    """The order fills whole before the cancel the venue took is made, the
    fill's report answered or not, and is then cut to 9: it works again."""
    if not booked:
        desk.book.away[PLC] = "reply lost"
    await desk.fills("1", 4)
    assert desk.venue.held["1"].status == "filled" and len(_cancels(desk)) == 1
    desk.venue.true["1"].prints[-1] = (Decimal(3), Decimal(230))
    desk.venue.state("1")
    desk.venue.slow = False
    await desk.poll()
    desk.book.away.clear()
    await desk.poll(2)


@pytest.mark.parametrize("booked", [True, False], ids=["booked", "not answered"])
@pytest.mark.parametrize("by", ["the desk", "a stop"])
def test_a_cancel_of_an_order_filled_then_cut_is_asked_for_again(by: str, booked: bool) -> None:
    """Whether the book had answered the fill does not decide it."""
    desk = Desk()
    desk.venue.slow = True

    async def steps() -> None:
        await desk.places()
        await desk.fills("1", 6)
        if by == "a stop":
            await _instructed(desk, STOP)
            await desk.poll()
        else:
            await desk.book.hear(_asks(desk, CANCEL, "CRQ-1"))
        await _filled_then_cut(desk, booked)
        await desk.poll(9)

    run(steps())
    assert len(_cancels(desk)) == 2 and desk.venue.held["1"].status == "canceled"
    assert len(desk.told(CANCELLED)) == 1 and not desk.book.trader.shown.error


@pytest.mark.parametrize("late", [False, True], ids=["listed filled", "a late listing"])
def test_a_cancel_of_an_order_filled_whole_is_not_sent_again(late: bool) -> None:
    desk = Desk()
    desk.venue.slow = True

    async def steps() -> None:
        await desk.places()
        await desk.fills("1", 6)
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-1"))
        desk.book.away[PLC] = "reply lost"
        before = desk.venue.held["1"]
        await desk.fills("1", 4)
        filled = desk.venue.held["1"]
        if late:
            desk.venue.held["1"] = before
            await desk.poll(2)
            desk.venue.held["1"] = filled
        desk.book.away.clear()
        await desk.poll(9)

    run(steps())
    assert len(_cancels(desk)) == 1 and not desk.book.trader.shown.error


def test_a_cancel_closed_before_a_later_change_is_not_sent_again() -> None:
    """The refusal of a replace closes the cancel in the book, and the desk
    asks for a price instead: the order, cut after it filled, works on."""
    desk = Desk("total", new_orders=False)
    desk.venue.slow = True

    async def steps() -> None:
        await desk.places()
        await desk.fills("1", 6)
        desk.venue.fails["replace"] = ["unanswered"]
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-1", limit_price=testing.money("7")))
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-2"))
        held = desk.venue.held["1"]
        await desk.book.trader.on_update("order_replace_rejected", held, None, "")
        assert [r.change_request_id for r in desk.book.pending_changes(PLC)] == ["CRQ-1"]
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-3", limit_price=testing.money("8")))
        await _filled_then_cut(desk, booked=False)
        await desk.poll(3)

    run(steps())
    assert len(_cancels(desk)) == 1 and desk.venue.held["1"].status == "partially_filled"


def test_a_cancel_open_still_is_sent_again_though_another_was_closed() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.fails["cancel"] = ["raising"]
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-1"))
        _asks(desk, CANCEL, "CRQ-2")
        desk.book.of(PLC).change_requests[-1].outcome = ops.CHANGE_REQUEST_OUTCOME_REJECTED
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-3", limit_price=testing.money("7")))
        await desk.poll(2)

    run(steps())
    assert len(_cancels(desk)) == 2 and len(desk.told(CANCELLED)) == 1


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


# ── What is not sent, or not told, is named ───────────────────────────────


def test_a_replace_taken_then_closed_over_is_named_at_a_restart_by_what_works() -> None:
    """10 to 20 is taken in place, its reply lost, and a cancel after it
    refused: the book has 10, and the next process says what works."""
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await desk.places()
        desk.venue.fails["replace"] = ["taken, unanswered"]
        await desk.replaces(limit="", quantity="20")
        held = desk.book.of(PLC)
        held.CopyFrom(testing.asking(held, CANCEL, "CRQ-2"))
        held.change_requests[1].outcome = ops.CHANGE_REQUEST_OUTCOME_REJECTED
        await desk.restarts()
        await desk.poll(2)
        error = desk.book.trader.shown.error
        assert "comes to 20" in error and "for 10" in error
        assert "is not sent" not in error
        # Agreeing again, it is named no more.
        desk.venue.held["1"] = replace(desk.venue.held["1"], quantity=Decimal(10))
        await desk.poll()
        assert "comes to" not in desk.book.trader.shown.error

    run(steps())
    assert len(desk.sent) == 1


def test_a_quantity_changed_back_before_the_change_is_listed_is_refused() -> None:
    """10 to 12, then 12 to 10 while the listing still shows 10: with the
    quantity left out, 12 would work on under a book that has 10."""
    desk = Desk("total", left_out=True, new_orders=False)

    async def steps() -> None:
        await desk.places()
        before = desk.venue.held["1"]
        await desk.replaces(limit="", quantity="12")
        after, desk.venue.held["1"] = desk.venue.held["1"], before
        await desk.replaces(limit="", quantity="10")
        assert len(desk.sent) == 1 and "ask again" in desk.why()
        desk.venue.held["1"] = after
        await desk.poll()
        await desk.replaces(limit="", quantity="10")

    run(steps())
    assert desk.sent == [("1", Decimal(12)), ("1", Decimal(10))] and desk.most() == 10


def test_a_replace_closed_by_the_refusal_of_the_one_before_it_is_named() -> None:
    """The venue refuses the first with the second in the book and not heard:
    the second reads refused, and was never sent."""
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        asks = desk.venue.replace

        async def meanwhile(*args: Any) -> Any:
            _asks(desk, REPLACE, "CRQ-2", limit_price=testing.money("232"))
            return await asks(*args)

        desk.venue.replace = meanwhile  # type: ignore[assignment, method-assign]
        desk.venue.fails["replace"] = ["refused"]
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-1", limit_price=testing.money("231")))
        await desk.book.hear(desk.book.of(PLC))
        assert "CRQ-2 was not sent" in desk.book.trader.shown.error
        assert "ask again" in desk.book.trader.shown.error
        desk.venue.replace = asks  # type: ignore[method-assign]
        await desk.book.hear(_asks(desk, REPLACE, "CRQ-3", limit_price=testing.money("233")))
        assert "CRQ-2" not in desk.book.trader.shown.error

    run(steps())
    assert len(desk.sent) == 2


def test_a_cancel_of_an_order_filled_short_of_the_book_is_named() -> None:
    desk = Desk("total", new_orders=False)

    async def steps() -> None:
        await desk.places()
        # The venue made it an order for 5 by itself, and filled it.
        desk.venue.held["1"] = replace(desk.venue.held["1"], quantity=Decimal(5))
        await desk.fills("1", 5)
        await desk.poll()
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-1"))
        await desk.poll()

    run(steps())
    assert not _cancels(desk)
    error = desk.book.trader.shown.error
    assert "CRQ-1 is not sent" in error and "filled at 5" in error and "for 10" in error


@pytest.mark.parametrize("failed", [OSError("no space left"), TimeoutError("disk")])
def test_a_raw_record_that_cannot_be_kept_ends_no_poll_and_the_refusal_is_told(
    failed: Exception,
) -> None:
    desk = Desk("none")
    keeps = desk.venue.keep

    def keep(name: str, record: Any) -> str:
        if name == "offered":
            raise failed
        return keeps(name, record)

    async def steps() -> None:
        desk.venue.keep = keep  # type: ignore[method-assign]
        await desk.places()
        heard = _asks(desk, REPLACE, "CRQ-1", quantity=testing.decimal("12"))
        desk.book.trader._heard[PLC] = heard
        await desk.poll()

    run(steps())
    (told,) = desk.told(REJECTED)
    assert told.rejection_reason == UNSUPPORTED and told.raw_record.key == "unkept"


def test_each_replace_waiting_when_a_cancel_is_asked_for_is_named() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.fails["replace"] = ["unanswered"]
        await desk.replaces("231")
        await desk.replaces(limit="", quantity="8")
        await desk.replaces("232")
        desk.venue.fails["cancel"] = ["refused"]
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-4"))

    run(steps())
    assert "CRQ-2, CRQ-3 was not sent: a cancel" in desk.book.trader.shown.error


# ── A start sends nothing ─────────────────────────────────────────────────


@pytest.mark.parametrize("kind", [CANCEL, REPLACE], ids=["a cancel", "a replace"])
def test_what_is_asked_for_while_a_start_would_send_is_read_before_the_send(kind: Any) -> None:
    desk = Desk()
    accounts, other = desk.venue.accounts, "PLC-01JAE00000000000000000002"
    asked: list[int] = []

    async def meanwhile() -> Any:
        if not asked and not desk.book.trader.started.is_set():
            asked.append(1)
            held = desk.book.of(other)
            change = {} if kind == CANCEL else {"limit_price": testing.money("231")}
            held.CopyFrom(testing.asking(held, kind, "CRQ-1", **change))
        return await accounts()

    async def steps() -> None:
        _opened(desk)
        second = desk.book.placement(other)
        order = testing.order_of(second)
        del order.placements[:]
        order.order_id = second.order_id = "ORD-01JAE00000000000000000002"
        desk.book.orders.append(order)
        desk.book.placement_opened(order, second)
        desk.venue.accounts = meanwhile  # type: ignore[method-assign]
        await desk.restarts()
        assert not _places(desk)
        await desk.poll()

    run(steps())
    assert asked and [pid for _, pid in _places(desk)] == [PLC]


def test_a_stop_lifted_while_a_start_reads_cancels_nothing() -> None:
    desk = Desk()

    async def steps() -> None:
        await desk.places()
        await _instructed(desk, STOP)
        desk.book.restarted()
        await desk.book.trader.start()
        desk.book.instructions[2:] = []
        desk.book.trader.instructions.clear()
        desk.book.trader.started.set()
        await desk.poll()

    run(steps())
    assert not _cancels(desk)


def test_a_stop_in_force_at_a_start_cancels_before_the_first_poll_reads_the_venue() -> None:
    desk = Desk()

    async def steps() -> None:
        await desk.places()
        await _instructed(desk, STOP)
        await desk.restarts()
        assert not _cancels(desk)
        desk.venue.unread = 1
        await desk.poll()

    run(steps())
    assert len(_cancels(desk)) == 1


# ── What the page says of a change passed over ────────────────────────────


@pytest.mark.parametrize("restarts", [False, True])
def test_a_replace_passed_over_and_read_applied_is_named(restarts: bool) -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.unread = 1
        await desk.replaces(limit="", quantity="8")
        desk.venue.fails["cancel"] = ["refused"]
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-2"))
        desk.requests += 1
        await desk.poll()
        if restarts:
            await desk.restarts()
        await desk.replaces("232")
        await desk.poll(2)

    run(steps())
    says = "was asked for before this process" if restarts else "was not sent"
    assert not desk.book.pending_changes(PLC)
    assert f"CRQ-1 {says}" in desk.book.trader.shown.error


def test_a_replace_an_earlier_process_sent_is_never_said_not_sent() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.book.failing["ReportPlacement"] = ["timed out"] * 3
        await desk.replaces(limit="", quantity="8")
        await desk.restarts()
        desk.book.failing.clear()
        await desk.replaces("232")
        await desk.poll(2)

    run(steps())
    error = desk.book.trader.shown.error
    assert "CRQ-1" in error and "CRQ-1 was not sent" not in error


def test_a_cancel_of_an_order_not_acknowledged_is_named() -> None:
    desk = Desk()

    async def steps() -> None:
        desk.venue.fails["place"] = ["unanswered"]
        await desk.places()
        await desk.book.hear(_asks(desk, CANCEL, "CRQ-1"))
        await desk.poll()

    run(steps())
    assert "CRQ-1 is not sent yet: the book has no ack" in desk.book.trader.shown.error


def test_a_replace_whose_order_is_not_read_is_named_and_sent_once_it_is() -> None:
    desk = Desk()

    async def steps() -> None:
        await desk.places()
        trader = desk.book.trader
        reads = trader._order_of

        async def not_there(placement: ops.Placement) -> None:
            return None

        trader._order_of = not_there  # type: ignore[method-assign]
        await desk.replaces("231")
        assert "CRQ-1 is not sent yet: its order is not in" in trader._said_unseen()
        trader._order_of = reads  # type: ignore[method-assign]
        await desk.poll()

    run(steps())
    assert len(desk.sent) == 1 and not desk.book.trader.shown.error


def test_a_refused_replaces_difference_is_named_until_the_two_agree() -> None:
    desk = Desk("total")

    async def steps() -> None:
        await desk.places()
        desk.venue.held["1"] = desk.venue.priced("1", "229")
        desk.venue.fails["replace"] = ["refused"]
        await desk.replaces("232")
        await desk.poll()
        assert "look at both" in desk.book.trader.shown.error
        desk.venue.held["1"] = desk.venue.priced("1", "230")
        await desk.poll()

    run(steps())
    assert not desk.book.trader.shown.error


def test_a_quantity_only_replace_keeps_the_limit_the_order_alone_states() -> None:
    desk = Desk("total")
    given: list[Any] = []
    replaces = desk.venue.replace

    async def seen(code: str, order: Any, order_id: str, change: Any) -> Any:
        given.append(change.limit)
        return await replaces(code, order, order_id, change)

    async def steps() -> None:
        desk.venue.replace = seen  # type: ignore[method-assign]
        await desk.places()
        desk.book.of(PLC).ClearField("limit_price")
        await desk.replaces(limit="", quantity="8")

    run(steps())
    assert given == [Decimal("230")]
