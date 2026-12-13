"""The one derivation of a venue execution ID, for a fill whose venue states
none, and the fact's key (contract 31; the book's posting rules, section 9
items 3 and 6; the bundle's `execution-id` and `fill-key` vectors, audience
`every-sdk`). Pure functions; core's `bor/src/execution_id.rs` is the second
implementation the vectors hold to.

`d1:` followed by the lowercase hexadecimal SHA-256 of P, P being seven
fields in order, each its length in bytes (4 bytes, big-endian, unsigned)
followed by its UTF-8 bytes: the label `meridian/execution-id/1`; the
venue's order ID exactly as stated; `sequence` or `index`; the sequence as
stated, or the fill index counted from 1, in base 10; the trade time in
nanoseconds since the epoch, base 10, `0` where the venue states none; the
fill's price and its own quantity, each a canonical decimal. Never a
cumulative quantity.

The connectivity Trader derives its fills' IDs with it, where a venue
states only an order's cumulative quantity (`fill_id`). A fill booked under
its earlier, cumulative ID is not derived again: the Trader derives only
what the venue states filled beyond what the book holds.
"""

from __future__ import annotations

import hashlib

#: The label hashed first, naming this derivation's form.
LABEL = "meridian/execution-id/1"

#: The prefix of a derived ID: `d1` names this derivation.
PREFIX = "d1:"

#: The most an exponent in a venue's decimal text may move its point: past
#: it the text is not read, rather than written out at any length.
MOST_EXPONENT = 1_000

_DIGITS = frozenset("0123456789")


def _ascii_digits(text: str) -> bool:
    return all(c in _DIGITS for c in text)


def canonical_decimal(text: str) -> str | None:
    """A decimal read from the venue's text exactly, never through a binary
    float, written canonically: `-` only below zero; the integer digits with
    no leading zero (`0` if none); then, only if the fraction is not zero,
    `.` and its digits with no trailing zero. No exponent, `+` or separator;
    zero is `0`. The text read is an optional sign, ASCII digits with at
    most one point and at least one digit, and an optional exponent (`e` or
    `E`, an optional sign, digits) of magnitude at most 1,000. None where
    the text is not such a decimal."""
    if not text:
        return None
    negative = text[0] == "-"
    rest = text[1:] if text[0] in "+-" else text
    at = min((i for i in (rest.find("e"), rest.find("E")) if i >= 0), default=-1)
    exponent = 0
    mantissa = rest
    if at >= 0:
        said = rest[at + 1 :]
        digits = said[1:] if said[:1] in ("+", "-") else said
        if not digits or not _ascii_digits(digits):
            return None
        exponent = int(said)
        if abs(exponent) > MOST_EXPONENT:
            return None
        mantissa = rest[:at]
    whole, _, fraction = mantissa.partition(".")
    if (not whole and not fraction) or not _ascii_digits(whole + fraction):
        return None
    # Every digit, and where the point falls among them once the exponent
    # has moved it.
    digits = whole + fraction
    point = len(whole) + exponent

    def digit_at(i: int) -> str:
        return digits[i] if 0 <= i < len(digits) else "0"

    last = max(len(digits), point)
    integer = "".join(digit_at(i) for i in range(max(point, 0))).lstrip("0") or "0"
    fraction = "".join(digit_at(i) for i in range(point, last)).rstrip("0")
    written = "-" if negative and (integer != "0" or fraction) else ""
    written += integer
    if fraction:
        written += "." + fraction
    return written


def derived(
    venue_order_id: str,
    *,
    sequence: str | int | None = None,
    index: int | None = None,
    trade_time_ns: int = 0,
    price: str,
    quantity: str,
) -> str | None:
    """The venue execution ID derived for a fill the venue states with no ID
    of its own: its order ID exactly as stated (never trimmed, case-changed
    or normalised), its place -- the venue's own trade `sequence` as stated
    (text byte for byte; a number with no text form in base 10), or else
    its fill `index` among the order's fills counted from 1 -- the trade
    time the venue states (0 where none), and its price and own quantity as
    the venue's text. None where it derives nothing: an empty order ID, a
    price or quantity that is not a decimal, an empty sequence or a fill
    index of 0."""
    if trade_time_ns < 0:
        raise ValueError(f"a trade time is not before the epoch: {trade_time_ns}")
    if not venue_order_id:
        return None
    price_written = canonical_decimal(price)
    quantity_written = canonical_decimal(quantity)
    if price_written is None or quantity_written is None:
        return None
    if (sequence is None) == (index is None):
        raise ValueError("a fill's place is a sequence or an index, one of them")
    if sequence is not None:
        if isinstance(sequence, bool):
            raise TypeError("a sequence is the venue's text or a number, not a bool")
        if isinstance(sequence, int):
            if sequence < 0:
                raise ValueError(f"a sequence number is not below 0: {sequence}")
            place = ("sequence", str(sequence))
        elif sequence == "":
            return None
        else:
            place = ("sequence", sequence)
    else:
        assert index is not None
        if isinstance(index, bool) or index < 1:
            return None
        place = ("index", str(index))
    p = bytearray()
    for field in (
        LABEL,
        venue_order_id,
        *place,
        str(trade_time_ns),
        price_written,
        quantity_written,
    ):
        encoded = field.encode("utf-8")
        p += len(encoded).to_bytes(4, "big") + encoded
    return PREFIX + hashlib.sha256(p).hexdigest()


def fact_key(finality_level: int | None, venue_execution_id: str) -> str:
    """The fact's key (M3 row 48; M8 section 9 items 3 and 6): `fill:`, the
    fact's finality level as its `FinalityLevel` number in base 10 (0 where
    none is stated), `:`, then the venue execution ID, stated or derived.
    The level goes before the ID, which is arbitrary text, so a finality
    move gets a key of its own."""
    return f"fill:{finality_level or 0}:{venue_execution_id}"
