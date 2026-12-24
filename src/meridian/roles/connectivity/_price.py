"""The price of a fill the venue does not state, worked out from the order's
average before it and after it: the one place the `Trader` infers one.

A venue rounds its average. On a large order the rounding is worth more than
a small fill, so the difference of the two totals can be far from any price
the order traded at, or below nothing. Hence, in turn:

- the two averages are of the same kind: the venue's before and after, whose
  rounding mostly cancels, where the process holds the one before; what the
  book's fills were paid only where it does not (a restart, a bust, a fill
  found in the book);
- where the book, with this fill at the venue's average, is as near the
  venue's total as the rounding of the two averages allows, the average is
  the price: nothing in the figures says another. The book's total so stays
  with the venue's, however many fills are priced so;
- a price of nothing, or on the other side of nothing from the average, is
  sent only where the rounding cannot account for it: a spread or a future
  may truly trade there, and is not refused. Else the average is the price.
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

#: The places a venue's averages are taken to be rounded to until one is
#: stated to more: an average is read with its last zeros dropped, so one of
#: 10.00 says less than it was rounded to.
LEAST_PLACES = 2


def places_of(averages: Iterable[Decimal | None]) -> int:
    """The most places any of these averages is stated to."""
    return max(
        (-int(a.as_tuple().exponent) for a in averages if a is not None), default=LEAST_PLACES
    )


def average_of(filled: Decimal, average: Decimal | None) -> Decimal | None:
    """An order's average as the venue states it: one of 0 on a quantity
    filled is none."""
    return average if average or not filled else None


def inferred(
    before: Decimal,
    after: Decimal,
    average: Decimal,
    *,
    stood: Decimal | None,
    paid: Decimal | None,
    averages_to: int,
    places: int,
) -> tuple[Decimal, bool]:
    """The price of a fill that brought an order from `before` filled to
    `after`, at the venue's `average` then, and whether it was rounded.
    `stood` is the venue's average at `before`, None where the process does
    not hold it, and `paid` what the book's fills were paid, None where one's
    price is not known. The venue rounds to `averages_to` places; the price
    is rounded to `places`."""
    to = Decimal(1).scaleb(-places)
    said = average.quantize(to).normalize() or average
    was = paid if stood is None else stood * before
    if not before or was is None:
        return said, said != average
    slack = Decimal(5).scaleb(-averages_to - 1) * (after + before)
    if abs(average * before - (was if paid is None else paid)) <= slack:
        return said, said != average
    owed, quantity = average * after - was, after - before
    price = (owed / quantity).quantize(to)
    if not price or (abs(owed) <= slack and (price > 0) != (average > 0)):
        return said, said != average
    return price.normalize(), price * quantity != owed
