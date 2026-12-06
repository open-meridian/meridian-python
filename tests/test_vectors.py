"""Contract 31's golden vectors (the bundle's `contract/vectors/`, M8 §9 items
3 and 6; F-13): meridian-schema's at SCHEMA_REV, read-only, handed to the
test image as the `schema-vectors` context, never copied here. One test per
file. A file's `audience` says who must answer it: `every-sdk` (the token,
the execution-ID derivation, the fact's key) is answered here case by case;
`bundle-and-core` (the slot, the share rule, the scope statement's digest)
is core's, and the SDK holds no implementation of it, so its test holds the
audience: a family moved to `every-sdk` fails here until the SDK answers it.
"""

from __future__ import annotations

import json
import os
from decimal import Decimal
from pathlib import Path
from typing import Any

from meridian import _execution_id
from meridian.helpers import packages
from meridian.operations import Money
from meridian.suites import Recorder
from meridian.v1 import envelope_pb2

VECTORS = Path(os.environ.get("MERIDIAN_SCHEMA_VECTORS", "/schema-vectors"))


def family(name: str) -> dict[str, Any]:
    path = VECTORS / f"{name}.json"
    if not path.exists():
        raise AssertionError(
            f"the bundle's vectors {path} are not here: the test image takes them from "
            "meridian-schema at SCHEMA_REV (the schema-vectors build context)"
        )
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def cases(name: str, audience: str) -> list[dict[str, Any]]:
    held = family(name)
    assert held["audience"] == audience, (name, held["audience"])
    assert held["cases"], name
    return list(held["cases"])


def test_every_token_vector_is_the_bytes_the_bundle_says() -> None:
    """The routed token, alone and on the envelope (M3 row 3): the wire
    bindings this SDK ships encode each case to the bundle's bytes."""
    wrong = []
    for case in cases("token", "every-sdk"):
        given = dict(case["input"])
        kind = given.pop("message")
        if kind == "RoutedToken":
            message: Any = envelope_pb2.RoutedToken(
                epoch=int(given["epoch"]), generation=given["generation"], item=given["item"]
            )
        else:
            assert kind == "MessageMeta", case["name"]
            message = envelope_pb2.MessageMeta(
                shard_epoch=int(given["shard_epoch"]),
                shard_generation=given["shard_generation"],
                routed_tokens=[
                    envelope_pb2.RoutedToken(
                        epoch=int(t["epoch"]), generation=t["generation"], item=t["item"]
                    )
                    for t in given["routed_tokens"]
                ],
            )
        got = message.SerializeToString(deterministic=True).hex()
        if got != case["expected"]:
            wrong.append(f"{case['name']}: expected {case['expected']}, encoded {got}")
    assert not wrong, "\n".join(wrong)


def test_every_execution_id_vector_derives_as_the_bundle_says() -> None:
    """The one derivation (M8 §9 item 3; M3 row 42): `expected: null`
    derives nothing. A sequence stated as a number with no text form is
    written in base 10."""
    wrong = []
    for case in cases("execution-id", "every-sdk"):
        given = case["input"]
        got = _execution_id.derived(
            given["venue_order_id"],
            sequence=given.get("sequence"),
            index=given.get("index"),
            trade_time_ns=int(given["trade_time_ns"]),
            price=given["price"],
            quantity=given["quantity"],
        )
        if got != case["expected"]:
            wrong.append(f"{case['name']}: expected {case['expected']!r}, derived {got!r}")
    assert not wrong, "\n".join(wrong)


async def test_every_fill_key_vector_is_the_key_the_bundle_says() -> None:
    """The fact's key (M8 §9 items 3 and 6; M3 row 48): `fill:`, the
    finality level's number, `:`, the ID; no level stated is 0. And a
    package's fill and its legs are sent under it."""
    wrong = []
    for case in cases("fill-key", "every-sdk"):
        given = case["input"]
        got = _execution_id.fact_key(given["finality_level"], given["venue_execution_id"])
        if got != case["expected"]:
            wrong.append(f"{case['name']}: expected {case['expected']!r}, keyed {got!r}")
    assert not wrong, "\n".join(wrong)

    recorder = Recorder("broker-1")
    await packages.report_fill(
        recorder, placement_id="PLC-1", venue_account_code="A-1", venue_execution_id="EX:77:1",
        quantity=1, net_price=Money(Decimal("1.85"), "USD"),
        leg_fills=[packages.LegFill("INS-C1", "buy", 1, Money(Decimal("4.20"), "USD"), "L1")],
        trade_time_ns=1, trade_date="2026-10-23",
    )  # fmt: skip
    sent = recorder.on("ReportExecution")
    assert [s.idempotency_key for s in sent] == ["fill:4:EX:77:1", "fill:4:L1"]


def test_the_slot_vectors_are_core_s() -> None:
    """The slot (M3 row 18): `bundle-and-core`; the SDK places nothing by
    slot."""
    cases("slot", "bundle-and-core")


def test_the_share_vectors_are_core_s() -> None:
    """The share rule (M3 row 31): `bundle-and-core`; the SDK chooses no
    keeper."""
    cases("share", "bundle-and-core")


def test_the_scope_digest_vectors_are_core_s() -> None:
    """The scope statement's digest (M3 row 58): `bundle-and-core`; the SDK
    computes none."""
    cases("scope-digest", "bundle-and-core")
