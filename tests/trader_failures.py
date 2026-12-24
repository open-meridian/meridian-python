"""How a call fails in the generated sequences (`test_trader_sequences.py`): one
to the book, and one to the venue."""

from __future__ import annotations

from typing import Any

import grpc

from meridian.client import REFUSAL_METADATA, _translated
from meridian.roles.connectivity import VenueRefused, VenueUnanswered
from meridian.v1 import sidecar_pb2

STATUS = grpc.StatusCode
#: How a call to the book fails: recorded or not, and what the client raises.
#: The refusals are the wire's, through the client's own translation.
FAILURES: dict[str, tuple[bool, grpc.StatusCode, int, int]] = {
    "reply lost": (True, STATUS.DEADLINE_EXCEEDED, 0, 0),
    "recorded, then refused": (True, STATUS.RESOURCE_EXHAUSTED, 0, 0),
    "timed out": (False, STATUS.DEADLINE_EXCEEDED, 0, 0),
    "refused, no code": (False, STATUS.ABORTED, 0, 0),
    "overloaded": (
        False,
        STATUS.RESOURCE_EXHAUSTED,
        sidecar_pb2.REFUSAL_REASON_OVERLOADED,
        1,
    ),
    "database away": (
        False,
        STATUS.UNAVAILABLE,
        sidecar_pb2.REFUSAL_REASON_DATABASE_UNAVAILABLE,
        60,
    ),
    "claimed": (False, STATUS.ABORTED, sidecar_pb2.REFUSAL_REASON_CLAIMED, 0),
    "never": (False, STATUS.INVALID_ARGUMENT, 0, 0),
}
#: Those that say nothing of the act itself.
NO_ANSWER = sorted(set(FAILURES) - {"claimed", "never"})
#: How the venue fails a call: whether it took it, and what the adapter raises.
VENUE_FAILS: dict[str, tuple[bool, Any]] = {
    "refused": (False, lambda: VenueRefused("422", "refused", "")),
    "unanswered": (False, lambda: VenueUnanswered("timed out", "")),
    "taken, unanswered": (True, lambda: VenueUnanswered("timed out", "")),
    "raising": (False, lambda: RuntimeError("the adapter")),
    "taken, raising": (True, lambda: RuntimeError("the adapter")),
}


def raised(status: grpc.StatusCode, reason: int = 0, after: int = 0) -> Exception:
    said = sidecar_pb2.Refusal(reason=reason, retry_after_seconds=after)  # type: ignore[arg-type]
    beside = ((REFUSAL_METADATA, said.SerializeToString()),) if reason else ()
    failed = grpc.aio.AioRpcError(
        status, grpc.aio.Metadata(), grpc.aio.Metadata(*beside), "the book"
    )
    try:
        _translated("the act", failed, "key")
    except Exception as said_so:
        return said_so
    raise AssertionError("the client raised nothing")
