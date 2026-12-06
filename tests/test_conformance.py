"""This SDK and the Rust runtime answer to the same bytes.

A fixture pins field values, which shows two implementations agree about the
shape of a message. It does not show they agree on the wire, and field agreement
with byte divergence is the failure this project has already paid for twice:
once when one side spelled a lifecycle state the way its database column did,
once when the two sides invented different audiences for a signed assertion.
Both suites passed throughout, because each asserted against its own constant.

So the assertion here is against the pin, never against meridian-core. Neither
implementation becomes the authority by being written first.

It also catches the drift that packaging makes possible. This SDK pins a schema
revision; the design repo's pins are generated from whatever revision it reads.
If those diverge, a plugin is building against types the contract no longer
describes, and the first symptom would otherwise be a decode failure inside a
customer's deployment.

A fixture writes a number as a person reads one, `quantity: "12.5"`
(decisions/023). It is put on the wire here by this SDK's own conversion, the
one every typed operation uses, so the pin checks that conversion too: a
scale this SDK chose differently from the contract's fixture tooling would
be bytes that do not match.
"""

from __future__ import annotations

import base64
import importlib
import os
import pathlib
import pkgutil
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
import yaml
from google.protobuf import descriptor_pool, json_format, message_factory

import meridian.v1
from meridian import Figure
from meridian.operations import _decimal
from meridian.testing import heartbeat

# Importing a generated module registers its messages in the default
# descriptor pool, which is how a type named in a fixture is found by name.
# Every module found, rather than a list: a list was edited by hand each time
# core added a proto file, and a file it missed read as a contract whose
# messages did not exist (W8's did, on 2026-09-25).
for _module in pkgutil.iter_modules(meridian.v1.__path__):
    if _module.name.endswith("_pb2"):
        importlib.import_module(f"meridian.v1.{_module.name}")

SECTIONS = ("request", "reply", "event")

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

# The domain's Decimal and its plugin-facing mirror, which are one shape.
DECIMALS = {"meridian.v1.Decimal", "meridian.plugin.v1.Decimal"}


def on_the_wire(descriptor: Any, fields: Any, where: str) -> Any:
    """The fixture's fields with every Decimal in them as the wire carries it,
    found by the schema wherever it sits: inside a Money, inside a position."""
    if not isinstance(fields, dict):
        return fields
    out = {}
    for key, value in fields.items():
        field = descriptor.fields_by_name.get(key)
        target = field.message_type if field is not None else None
        if target is None or target.GetOptions().map_entry:
            out[key] = value
        elif isinstance(value, list):
            out[key] = [one(target, item, f"{where}.{key}") for item in value]
        else:
            out[key] = one(target, value, f"{where}.{key}")
    return out


def one(descriptor: Any, value: Any, where: str) -> Any:
    if descriptor.full_name not in DECIMALS:
        return on_the_wire(descriptor, value, where)
    assert isinstance(value, str), f"{where} is written {value!r}, not as a quoted decimal"
    wire = _decimal(Decimal(value), where)
    return {"high": str(wire.high), "low": str(wire.low), "scale": wire.scale}


def fixtures_root() -> pathlib.Path:
    """Where the contract's fixtures are.

    Not vendored and not optional. A conformance suite that skips itself when it
    cannot find what it checks against is indistinguishable from one that
    passes, which is the whole failure mode this file exists to catch.
    """
    raw = os.environ.get("MERIDIAN_FIXTURES")
    if not raw:
        raise RuntimeError(
            "MERIDIAN_FIXTURES is not set. These tests check this SDK against the "
            "contract's pinned bytes, which live in meridian-design; run them with "
            "`make conformance`."
        )
    root = pathlib.Path(raw)
    if not root.is_dir():
        raise RuntimeError(f"MERIDIAN_FIXTURES points at {root}, which is not a directory")
    return root


def pinned_messages() -> list[tuple[str, str, str, dict]]:
    """Every (fixture, section, proto type, declared fields) that carries a pin."""
    found: list[tuple[str, str, str, dict]] = []
    for path in sorted(fixtures_root().rglob("*.yaml")):
        fixture = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        pins = fixture.get("expected_proto_bytes_b64") or {}
        for section in SECTIONS:
            body = fixture.get(section)
            if not isinstance(body, dict) or "proto_type" not in body:
                continue
            if section not in pins:
                continue
            found.append((path.name, section, body["proto_type"], body))
    return found


def case_ids(case: tuple[str, str, str, dict]) -> str:
    return f"{case[0]}:{case[1]}"


@pytest.mark.parametrize("case", pinned_messages(), ids=case_ids)
def test_the_pinned_bytes_decode_and_re_encode_identically(
    case: tuple[str, str, str, dict],
) -> None:
    name, section, type_name, body = case
    fixture = yaml.safe_load((fixtures_root() / _find(name)).read_text(encoding="utf-8"))
    pin = base64.b64decode(fixture["expected_proto_bytes_b64"][section])

    pool = descriptor_pool.Default()
    # Raises when this SDK's schema revision has no such message, which is the
    # drift worth catching: the contract describes something the plugin cannot
    # build.
    klass = message_factory.GetMessageClass(pool.FindMessageTypeByName(type_name))

    decoded = klass()
    decoded.ParseFromString(pin)

    # Round-trip, so a field this SDK cannot represent shows up as bytes that
    # do not come back rather than as a value silently dropped.
    assert decoded.SerializeToString(deterministic=True) == pin

    # And the decoded message carries what the fixture says it carries, so a pin
    # that is self-consistent but wrong is still caught.
    expected = klass()
    json_format.ParseDict(
        on_the_wire(klass.DESCRIPTOR, body.get("fields") or {}, "fields"), expected
    )
    assert decoded == expected


def _find(name: str) -> pathlib.Path:
    (match,) = (p for p in fixtures_root().rglob(name))
    return match.relative_to(fixtures_root())


def _kinds_case(register: dict) -> dict:
    """The register fixture's case for what contract v16 added: a plugin at
    the edge declaring its kinds of raw record. From contract 31 every case
    declares v31, the floor, so the case is found by what it declares."""
    found = []
    for case in register["cases"]:
        declared = case.get("request_fields", {}).get("declaration", {})
        if declared.get("storage", {}).get("record_kinds"):
            found.append(case)
    (case,) = found
    return case


def test_there_are_pins_to_check() -> None:
    """A suite that found nothing is a suite that proves nothing.

    Without this, moving or renaming the fixtures directory turns every check
    above into zero collected tests and a green run.
    """
    assert len(pinned_messages()) >= 30


def test_the_heartbeats_figures_built_with_the_sdk_are_the_pinned_bytes() -> None:
    """A plugin's figures, given as meridian.Figure and put on the wire by the
    SDK's own conversion, are the bytes the heartbeat fixture pins: each kind
    of value, an as-of, a state and a why (W4.5)."""
    fixture = yaml.safe_load(
        (fixtures_root() / _find("heartbeat.yaml")).read_text(encoding="utf-8")
    )
    fields = fixture["request"]["fields"]
    assert {key for f in fields["figures"] for key in f} >= {
        "count",
        "decimal",
        "text",
        "at_ns",
        "as_of_ns",
        "state",
        "why",
    }

    def moment(ns: str | int) -> datetime:
        assert int(ns) % 1000 == 0, f"{ns} is finer than a datetime holds"
        return EPOCH + timedelta(microseconds=int(ns) // 1000)

    def figure(given: dict[str, Any]) -> Figure:
        if "count" in given:
            value: Any = int(given["count"])
        elif "decimal" in given:
            value = Decimal(given["decimal"])
        elif "text" in given:
            value = given["text"]
        else:
            value = moment(given["at_ns"])
        return Figure(
            given["label"],
            value,
            as_of=moment(given["as_of_ns"]) if "as_of_ns" in given else None,
            state=given.get("state"),
            why=given.get("why"),
        )

    built = heartbeat(
        healthy=fields["healthy"],
        detail=fields["detail"],
        figures=[figure(given) for given in fields["figures"]],
        not_carried_seen={
            (seen["scheme"], seen["name"]): int(seen["count"])
            for seen in fields.get("not_carried_seen", [])
        },
    )
    pin = base64.b64decode(fixture["expected_proto_bytes_b64"]["request"])
    assert built.SerializeToString(deterministic=True) == pin


async def test_a_filing_and_a_read_made_with_the_sdk_are_the_pinned_bytes(sidecar) -> None:
    """A ticket filed for a person through `plugin.file_ticket`, and what it
    filed read back through `plugin.filed_tickets`, reach the sidecar as the
    bytes the two fixtures pin (W4.12, contract v13), each with the person's
    assertion as the call's `meridian-caller` metadata."""
    import meridian
    from meridian.testing import caller_header

    def pinned(name: str) -> tuple[dict[str, Any], bytes]:
        fixture = yaml.safe_load((fixtures_root() / _find(name)).read_text(encoding="utf-8"))
        return (
            fixture["request"]["fields"],
            base64.b64decode(fixture["expected_proto_bytes_b64"]["request"]),
        )

    filed, filed_pin = pinned("file-ticket-for-person.yaml")
    read, read_pin = pinned("filed-tickets.yaml")
    ben = caller_header("read", read={"ACC-GROWTH"}, subject="local|ben")

    service, address = sidecar
    plugin = await meridian.connect(address, heartbeat=False, roles=[])
    try:
        await plugin.file_ticket(
            title=filed["title"],
            seen=filed["seen"],
            kind=filed["kind"],
            concerns=filed["concerns"]["kind"],
            step=filed["step"],
            operation=filed["operation"],
            references=[meridian.TicketReference(**given) for given in filed["references"]],
            idempotency_key=filed["idempotency_key"],
            for_caller=ben,
        )
        await plugin.filed_tickets(for_caller=ben, idempotency_keys=read["idempotency_keys"])
    finally:
        await plugin.leave()

    ((sent, filed_for),) = service.filings
    ((asked, read_for),) = service.filed_reads
    assert sent.SerializeToString(deterministic=True) == filed_pin
    assert asked.SerializeToString(deterministic=True) == read_pin
    assert filed_for == read_for == ben


async def test_activity_and_its_reads_made_with_the_sdk_are_the_pinned_bytes(sidecar) -> None:
    """An activity reported through `plugin.record_activity`, its numbers put
    on the wire by the SDK's own conversion, is the request the
    record-activity fixture pins once the sidecar stamps its account from the
    link; the reads of activity and of sync statuses are their fixtures'
    requests as sent (W2.10, W2.11, W2.14, contract v14)."""
    import meridian
    from meridian.plugin.v1 import operations_pb2 as ops
    from meridian.v1 import holdings_pb2

    def pinned(name: str, section: str = "request") -> tuple[dict[str, Any], bytes]:
        fixture = yaml.safe_load((fixtures_root() / _find(name)).read_text(encoding="utf-8"))
        return (
            fixture[section]["fields"],
            base64.b64decode(fixture["expected_proto_bytes_b64"][section]),
        )

    recorded, recorded_pin = pinned("record-activity.yaml")
    listed, listed_pin = pinned("list-activities.yaml")
    statuses, statuses_pin = pinned("list-sync-statuses.yaml")
    given = recorded["activity"]

    service, address = sidecar
    service.operations.links[recorded["external_account_id"]] = recorded["account_id"]
    plugin = await meridian.connect(address, heartbeat=False, roles=[])
    try:
        await plugin._acts.record_activity(
            external_account_id=recorded["external_account_id"],
            source=recorded["source"],
            activity=meridian.CustodialActivity(
                external_activity_id=given["external_activity_id"],
                kind=given["kind"],
                instrument_id=given["instrument_id"],
                trade_date=given["trade_date"],
                settlement_date=given["settlement_date"],
                units=Decimal(given["units"]),
                price=meridian.Money(Decimal(given["price"]["amount"]), "USD"),
                amount=meridian.Money(Decimal(given["amount"]["amount"]), "USD"),
                description=given["description"],
                raw_record=meridian.RawRecordRef(**given["raw_record"]),
            ),
        )
        await plugin._acts.list_activities(
            account_id=listed["account_id"],
            trade_date_from=listed["trade_date_from"],
            trade_date_to=listed["trade_date_to"],
            page_size=listed["page_size"],
            cursor=listed["cursor"],
        )
        await plugin._acts.list_sync_statuses(
            account_id=statuses["account_id"],
            page_size=statuses["page_size"],
            cursor=statuses["cursor"],
        )
    finally:
        await plugin.leave()

    sent, read_activity, read_statuses = (
        service.operations.sent[0],
        *service.operations.reads,
    )
    # The sidecar's half: the account the link names (stamped.tsv).
    stamped = holdings_pb2.RecordActivityRequest.FromString(sent.SerializeToString())
    stamped.account_id = recorded["account_id"]
    assert stamped.SerializeToString(deterministic=True) == recorded_pin
    assert read_activity.SerializeToString(deterministic=True) == listed_pin
    assert read_statuses.SerializeToString(deterministic=True) == statuses_pin

    # And what the street answers reads back whole as the SDK's results.
    for name, result in (
        ("list-activities.yaml", ops.ListActivitiesResult),
        ("list-sync-statuses.yaml", ops.ListSyncStatusesResult),
    ):
        _, reply_pin = pinned(name, "reply")
        assert result.FromString(reply_pin).SerializeToString(deterministic=True) == reply_pin


async def test_a_re_resolution_made_with_the_sdk_is_the_pinned_bytes(sidecar) -> None:
    """An activity re-resolved through `plugin.re_resolve_activity`, its
    provenance put on the wire by the SDK's own conversion, is the request
    the re-resolve-activity fixture pins once the sidecar stamps its account
    from the link; the reply, and the event and record operations hears and
    reads, read back whole as the SDK's types (W2.15, W2.16, contract v15)."""
    import meridian
    from meridian.plugin.v1 import operations_pb2 as ops
    from meridian.v1 import holdings_pb2

    def pinned(name: str, section: str = "request") -> tuple[dict[str, Any], bytes]:
        fixture = yaml.safe_load((fixtures_root() / _find(name)).read_text(encoding="utf-8"))
        return (
            fixture[section]["fields"],
            base64.b64decode(fixture["expected_proto_bytes_b64"][section]),
        )

    asked, asked_pin = pinned("re-resolve-activity.yaml")
    _, reply_pin = pinned("re-resolve-activity.yaml", "reply")
    heard, heard_pin = pinned("activity-re-resolved.yaml", "event")

    service, address = sidecar
    service.operations.links[asked["external_account_id"]] = asked["account_id"]
    # The activity it names, recorded first, as the street holds it.
    service.operations.activities.append(
        ops.ActivityRecordedEvent(
            activity_id="ACT-1",
            account_id=asked["account_id"],
            source=asked["source"],
            activity=ops.CustodialActivity(external_activity_id=asked["external_activity_id"]),
        )
    )
    plugin = await meridian.connect(address, heartbeat=False, roles=[])
    try:
        await plugin._acts.re_resolve_activity(
            external_account_id=asked["external_account_id"],
            source=asked["source"],
            external_activity_id=asked["external_activity_id"],
            instrument_id=asked["instrument_id"],
            provenance=meridian.Provenance(**asked["provenance"]),
            resolved_at_ns=asked["resolved_at_ns"],
        )
    finally:
        await plugin.leave()

    (sent,) = service.operations.sent
    stamped = holdings_pb2.ReResolveActivityRequest.FromString(sent.SerializeToString())
    stamped.account_id = asked["account_id"]
    assert stamped.SerializeToString(deterministic=True) == asked_pin

    reply = ops.ReResolveActivityResult.FromString(reply_pin)
    assert reply.SerializeToString(deterministic=True) == reply_pin
    event = ops.ActivityReResolvedEvent.FromString(heard_pin)
    assert event.SerializeToString(deterministic=True) == heard_pin
    assert event.re_resolution.account_id == heard["re_resolution"]["account_id"]
    assert event.re_resolution.provenance.kind == ops.PROVENANCE_KIND_SUPPLIED


@pytest.mark.parametrize(
    ("name", "role", "reads", "writes"),
    [
        ("open-plugin-interface.yaml", "oms", {"ACC-1", "ACC-2"}, {"ACC-1"}),
        ("act-for-person.yaml", "custody", {"ACC-GROWTH"}, {"ACC-GROWTH"}),
    ],
)
def test_the_pinned_claims_read_as_each_roles_level_and_accounts(
    name: str, role: str, reads: set[str], writes: set[str]
) -> None:
    """The claims the dashboard mints, as their fixtures pin them from
    contract v15: each role's entry read by `Caller`, its accounts resolved
    from their positions in the claims' read accounts (W6.9, W4.9)."""
    from meridian import Caller
    from meridian.v1 import sidecar_pb2

    fixture = yaml.safe_load((fixtures_root() / _find(name)).read_text(encoding="utf-8"))
    if name == "open-plugin-interface.yaml":
        assertion = base64.b64decode(fixture["expected_proto_bytes_b64"]["request"])
    else:
        given = fixture["request"]["fields"]["acting_for"]
        assertion = sidecar_pb2.CallerAssertion(
            claims=base64.b64decode(given["claims"]),
            signature=base64.b64decode(given["signature"]),
            key_id=given["key_id"],
        ).SerializeToString()
    caller = Caller.from_header(base64.urlsafe_b64encode(assertion).decode().rstrip("="))
    assert caller.level == sidecar_pb2.ACCESS_LEVEL_WRITE
    assert caller.roles == {role: sidecar_pb2.ACCESS_LEVEL_WRITE}
    assert caller.level_for(role) == sidecar_pb2.ACCESS_LEVEL_WRITE
    assert caller.read_for(role) == reads and caller.write_for(role) == writes
    assert (caller.read, caller.write) == (reads, writes), "equal to the whole, one role"


async def test_a_move_made_with_the_sdk_is_the_pinned_bytes(
    sidecar, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A unit archived through `plugin.archive_unit`, its rule the kind's
    window setting and value as the SDK names it, is the request the
    record-move fixture pins; the reply reads back whole (W4.13, contract
    v16). The kind it names is declared as the register fixture's v16 case
    declares it."""
    import meridian
    from meridian.v1 import sidecar_pb2

    fixture = yaml.safe_load((fixtures_root() / _find("record-move.yaml")).read_text("utf-8"))
    asked = fixture["request"]["fields"]
    pins = fixture["expected_proto_bytes_b64"]
    register = yaml.safe_load((fixtures_root() / _find("register.yaml")).read_text("utf-8"))
    v16 = _kinds_case(register)
    declared = v16["request_fields"]["declaration"]["storage"]
    storage = meridian.Storage(
        retention_days=declared["retention_days"],
        kinds=[meridian.RecordKind(**kind) for kind in declared["record_kinds"]],
    )

    granted, archive = tmp_path / "storage", tmp_path / "archive"
    (granted / asked["unit"]).mkdir(parents=True)
    (granted / asked["unit"] / "act-1.json").write_text("{}")
    archive.mkdir()
    monkeypatch.setenv("MERIDIAN_STORAGE_DIR", str(granted))
    monkeypatch.setenv("MERIDIAN_ARCHIVE_DIR", str(archive))
    window, value = asked["rule"].split(" ")

    service, address = sidecar
    service.settings = [
        sidecar_pb2.SettingsDelivery(
            values=[
                sidecar_pb2.SettingValue(name=window, value=value),
                sidecar_pb2.SettingValue(
                    name=f"{asked['record_kind']}_past_window", value="archived"
                ),
            ]
        )
    ]
    plugin = await meridian.connect(
        address, heartbeat=False, declaration=meridian.Declaration(storage=storage), roles=[]
    )
    try:
        async for _ in plugin.settings():
            break
        await plugin.archive_unit(
            asked["record_kind"],
            asked["unit"],
            record_count=asked["record_count"],
            first_received_ns=asked["first_received_ns"],
            last_received_ns=asked["last_received_ns"],
        )
    finally:
        await plugin.leave()

    ((sent, _, _),) = service.moves
    assert sent.SerializeToString(deterministic=True) == base64.b64decode(pins["request"])
    reply = sidecar_pb2.RecordMoveReply.FromString(base64.b64decode(pins["reply"]))
    assert reply.SerializeToString() == base64.b64decode(pins["reply"])


async def test_the_v16_declaration_and_heartbeat_cases_are_what_the_sdk_sends(
    sidecar, tmp_path, monkeypatch
) -> None:
    """The register fixture's v16 case is the declaration the SDK sends, its
    four window settings beside it; the heartbeat fixture's v16 cases are what
    `plugin.stored` puts on the heartbeat (W4.1, W4.5, W6.11), each kind's
    `bytes` the SDK's, from an index holding that much archived."""
    import json

    from google.protobuf import json_format as _json

    import meridian
    from meridian.v1 import sidecar_pb2

    register = yaml.safe_load((fixtures_root() / _find("register.yaml")).read_text("utf-8"))
    v16 = _kinds_case(register)
    given = v16["request_fields"]["declaration"]
    declaration = meridian.Declaration(
        settings=[meridian.Setting(name, secret=True) for name in given["secret_settings"]],
        storage=meridian.Storage(
            retention_days=given["storage"]["retention_days"],
            kinds=[meridian.RecordKind(**kind) for kind in given["storage"]["record_kinds"]],
        ),
    )
    expected = sidecar_pb2.PluginDeclaration()
    _json.ParseDict(given, expected)
    beat = yaml.safe_load((fixtures_root() / _find("heartbeat.yaml")).read_text("utf-8"))
    accepted = [
        case["request_fields"]["stored"]
        for case in beat["cases"]
        if "status" not in case and "stored" in case.get("request_fields", {})
    ]
    assert len(accepted) == 2, "the fixture's two accepted v16 cases"

    # The SDK's index, holding as many bytes archived of each kind as the
    # fixture says: the bytes are its, never the plugin's.
    monkeypatch.setenv("MERIDIAN_STORAGE_DIR", str(tmp_path))
    index = tmp_path / ".meridian" / "archive" / "index.json"
    index.parent.mkdir(parents=True)
    units = {}
    for span in accepted[0]:
        if int(span.get("bytes", 0)):
            unit = f"{span['record_kind']}/archived"
            units[unit] = {
                "record_kind": span["record_kind"],
                "unit": unit,
                "record_count": 1,
                "first_received_ns": 1,
                "last_received_ns": 1,
                "state": "archived",
                "files": {"": [int(span["bytes"]), "0" * 64]},
            }
    index.write_text(json.dumps({"units": units}))

    service, address = sidecar
    plugin = await meridian.connect(address, heartbeat=False, declaration=declaration, roles=[])
    heard = []
    try:
        for stored in accepted:
            plugin.stored = [
                _json.ParseDict({**span, "bytes": "0"}, sidecar_pb2.StoredSpan())
                for span in stored
            ]
            await plugin.report(healthy=True)
            heard.append(list(service.heartbeats[-1].stored))
    finally:
        await plugin.leave()

    (sent,) = service.registered
    assert sent.schema_version == meridian.SCHEMA_VERSION
    # From contract v25 the declaration also carries what registration sends
    # (its settings among them); the v16 case is the rest of it, byte for byte.
    v16_part = sidecar_pb2.PluginDeclaration()
    v16_part.CopyFrom(sent.declaration)
    for v25 in ("settings", "interface", "tools", "reads_external_accounts", "documentation"):
        v16_part.ClearField(v25)
    assert v16_part.SerializeToString(deterministic=True) == expected.SerializeToString(
        deterministic=True
    )
    assert [held.name for held in sent.declaration.settings] == given["secret_settings"]
    names = [s.name for s in sent.settings if not s.secret]
    assert names == [
        "activity_window_days",
        "activity_past_window",
        "responses_window_days",
        "responses_past_window",
    ]
    for stored, beat_heard in zip(accepted, heard, strict=True):
        wanted = [_json.ParseDict(span, sidecar_pb2.StoredSpan()) for span in stored]
        assert beat_heard == wanted


async def test_the_lakes_commands_and_reads_made_with_the_sdk_are_the_pinned_bytes(
    sidecar,
) -> None:
    """A data plugin's batch of prices and of bars, its decline of a want, a venue
    resolved, and a reader's reads, each made through the SDK's typed
    operations -- its dates given as dates, its numbers put on the wire by its
    own conversion -- are the requests the lake's fixtures pin; and what the
    lake answers and delivers reads back whole (W10.4 to W10.7, W3.14,
    contract v18)."""
    from datetime import date

    import meridian
    from meridian.plugin.v1 import operations_pb2 as ops
    from meridian.v1 import lake_pb2, reference_pb2

    def pinned(name: str, section: str = "request") -> tuple[dict[str, Any], bytes]:
        fixture = yaml.safe_load((fixtures_root() / _find(name)).read_text(encoding="utf-8"))
        return (
            fixture[section]["fields"],
            base64.b64decode(fixture["expected_proto_bytes_b64"][section]),
        )

    def meta(given: dict[str, Any]) -> meridian.ObservationMeta:
        return meridian.ObservationMeta(
            row_key=given["row_key"],
            subjects=[meridian.SubjectRef(**s) for s in given["subjects"]],
            source=meridian.Source(**given["source"]),
            valid_from_ns=given["valid_from_ns"],
            valid_until_ns=given["valid_until_ns"],
            business_date=date.fromisoformat(given["business_date"]),
            source_times=[meridian.SourceTime(**t) for t in given.get("source_times", [])],
            raw=meridian.RawRecordRef(**given["raw"]),
        )

    def money(given: dict[str, Any]) -> meridian.Money:
        return meridian.Money(Decimal(given["amount"]), given["currency_code"])

    prices, prices_pin = pinned("record-prices.yaml")
    bars, bars_pin = pinned("record-bars.yaml")
    declined, declined_pin = pinned("decline-want.yaml")
    listed, listed_pin = pinned("list-prices.yaml")
    ranged, ranged_pin = pinned("list-bars.yaml")
    venue, venue_pin = pinned("resolve-venue.yaml")

    from meridian.v1 import sidecar_pb2

    service, address = sidecar
    service.roles = ("data",)
    # The two instances' datasets the fixtures' rows name, as declared.
    service.operations.lake.datasets = {
        "coinbase-1:daily": sidecar_pb2.DatasetDeclaration(key="daily", vendor="Coinbase"),
        "alpaca-1:daily": sidecar_pb2.DatasetDeclaration(key="daily", vendor="Alpaca"),
    }
    plugin = await meridian.connect(address, heartbeat=False, roles=[])
    try:
        price = prices["prices"][0]
        await plugin._acts.record_prices(
            prices=[
                meridian.Price(
                    meta=meta(price["meta"]),
                    kind=price["kind"],
                    price=money(price["price"]),
                    basis=price["basis"],
                )
            ]
        )
        bar = bars["bars"][0]
        await plugin._acts.record_bars(
            bars=[
                meridian.Bar(
                    meta=meta(bar["meta"]),
                    open=money(bar["open"]),
                    high=money(bar["high"]),
                    low=money(bar["low"]),
                    close=money(bar["close"]),
                    volume=Decimal(bar["volume"]),
                    vwap=money(bar["vwap"]),
                    trade_count=bar["trade_count"],
                )
            ]
        )
        await plugin._acts.decline_want(
            want_id=declined["want_id"],
            subjects=[meridian.SubjectRef(**s) for s in declined["subjects"]],
            reason=declined["reason"],
        )
        await plugin._acts.list_prices(
            subjects=[meridian.SubjectRef(**s) for s in listed["subjects"]],
            kinds=listed["kinds"],
            business_date=date.fromisoformat(listed["business_date"]),
        )
        await plugin._acts.list_bars(
            subjects=[meridian.SubjectRef(**s) for s in ranged["subjects"]],
            interval_ns=ranged["interval_ns"],
            valid_from_ns=ranged["valid_from_ns"],
            valid_until_ns=ranged["valid_until_ns"],
        )
        await plugin._acts.resolve_venue(
            identifiers=[meridian.Identifier(**i) for i in venue["identifiers"]],
            as_of_ns=venue["as_of_ns"],
        )
    finally:
        await plugin.leave()

    by_type = {type(sent).__name__: sent for sent in service.operations.sent}
    for params, domain, pin in (
        ("RecordPricesParams", lake_pb2.RecordPricesRequest, prices_pin),
        ("RecordBarsParams", lake_pb2.RecordBarsRequest, bars_pin),
        ("DeclineWantParams", lake_pb2.DeclineWantRequest, declined_pin),
        ("ListPricesParams", lake_pb2.ListPricesRequest, listed_pin),
        ("ListBarsParams", lake_pb2.ListBarsRequest, ranged_pin),
        ("ResolveVenueParams", reference_pb2.ResolveVenueRequest, venue_pin),
    ):
        sent = domain.FromString(by_type[params].SerializeToString())
        assert sent.SerializeToString(deterministic=True) == pin, params

    # What the lake answers and delivers reads back whole as the SDK's.
    for name, section, message in (
        ("record-prices.yaml", "reply", ops.RecordPricesResult),
        ("list-prices.yaml", "reply", ops.ListPricesResult),
        ("list-bars.yaml", "reply", ops.ListBarsResult),
        ("resolve-venue.yaml", "reply", ops.ResolveVenueResult),
        ("observations-wanted.yaml", "event", ops.ObservationsWantedEvent),
        ("prices-recorded.yaml", "event", ops.PricesRecordedEvent),
        ("bars-recorded.yaml", "event", ops.BarsRecordedEvent),
        ("want-withdrawn.yaml", "event", ops.WantWithdrawnEvent),
        ("list-datasets.yaml", "reply", ops.ListDatasetsResult),
    ):
        _, reply_pin = pinned(name, section)
        assert message.FromString(reply_pin).SerializeToString(deterministic=True) == reply_pin


async def test_the_lakes_trades_and_quotes_made_with_the_sdk_are_the_pinned_bytes(
    sidecar,
) -> None:
    """A data plugin's batch of trades and of quotes, and a reader's reads of them --
    over a range, and the latest quotes -- each made through the SDK's typed
    operations, are the requests the lake's fixtures pin; and what the lake
    answers and delivers reads back whole (W10.4 to W10.6, contract v19)."""
    import meridian
    from meridian.plugin.v1 import operations_pb2 as ops
    from meridian.v1 import lake_pb2, sidecar_pb2

    def pinned(name: str, section: str = "request") -> tuple[dict[str, Any], bytes]:
        fixture = yaml.safe_load((fixtures_root() / _find(name)).read_text(encoding="utf-8"))
        return (
            fixture[section]["fields"],
            base64.b64decode(fixture["expected_proto_bytes_b64"][section]),
        )

    def meta(given: dict[str, Any]) -> meridian.ObservationMeta:
        return meridian.ObservationMeta(
            row_key=given["row_key"],
            subjects=[meridian.SubjectRef(**s) for s in given["subjects"]],
            source=meridian.Source(**given["source"]),
            valid_from_ns=given["valid_from_ns"],
            source_times=[meridian.SourceTime(**t) for t in given.get("source_times", [])],
            raw=meridian.RawRecordRef(**given["raw"]),
        )

    def money(given: dict[str, Any]) -> meridian.Money:
        return meridian.Money(Decimal(given["amount"]), given["currency_code"])

    trades, trades_pin = pinned("record-trades.yaml")
    quotes, quotes_pin = pinned("record-quotes.yaml")
    ranged, ranged_pin = pinned("list-trades.yaml")
    latest, latest_pin = pinned("list-quotes.yaml")

    service, address = sidecar
    service.roles = ("data",)
    service.operations.lake.datasets = {
        "coinbase-1:trades": sidecar_pb2.DatasetDeclaration(key="trades", vendor="Coinbase"),
        "coinbase-1:live": sidecar_pb2.DatasetDeclaration(key="live", vendor="Coinbase"),
    }
    plugin = await meridian.connect(address, heartbeat=False, roles=[])
    try:
        trade = trades["trades"][0]
        await plugin._acts.record_trades(
            trades=[
                meridian.Trade(
                    meta=meta(trade["meta"]),
                    price=money(trade["price"]),
                    quantity=Decimal(trade["quantity"]),
                    attributes=meridian.TradeAttributes(
                        consolidated=meridian.Eligibility(
                            **trade["attributes"]["consolidated"]
                        ),
                        market_centre=meridian.Eligibility(
                            **trade["attributes"]["market_centre"]
                        ),
                    ),
                    aggressor=trade["aggressor"],
                    source_sequence=trade["source_sequence"],
                )
            ]
        )
        quote = quotes["quotes"][0]
        await plugin._acts.record_quotes(
            quotes=[
                meridian.Quote(
                    meta=meta(quote["meta"]),
                    bid=money(quote["bid"]),
                    ask=money(quote["ask"]),
                    bid_quantity=Decimal(quote["bid_quantity"]),
                    ask_quantity=Decimal(quote["ask_quantity"]),
                )
            ]
        )
        await plugin._acts.list_trades(
            subjects=[meridian.SubjectRef(**s) for s in ranged["subjects"]],
            valid_from_ns=ranged["valid_from_ns"],
            valid_until_ns=ranged["valid_until_ns"],
        )
        await plugin._acts.list_quotes(
            subjects=[meridian.SubjectRef(**s) for s in latest["subjects"]]
        )
    finally:
        await plugin.leave()

    by_type = {type(sent).__name__: sent for sent in service.operations.sent}
    for params, domain, pin in (
        ("RecordTradesParams", lake_pb2.RecordTradesRequest, trades_pin),
        ("RecordQuotesParams", lake_pb2.RecordQuotesRequest, quotes_pin),
        ("ListTradesParams", lake_pb2.ListTradesRequest, ranged_pin),
        ("ListQuotesParams", lake_pb2.ListQuotesRequest, latest_pin),
    ):
        sent = domain.FromString(by_type[params].SerializeToString())
        assert sent.SerializeToString(deterministic=True) == pin, params

    for name, section, message in (
        ("record-trades.yaml", "reply", ops.RecordTradesResult),
        ("record-quotes.yaml", "reply", ops.RecordQuotesResult),
        ("list-trades.yaml", "reply", ops.ListTradesResult),
        ("list-quotes.yaml", "reply", ops.ListQuotesResult),
        ("trades-recorded.yaml", "event", ops.TradesRecordedEvent),
        ("quotes-recorded.yaml", "event", ops.QuotesRecordedEvent),
    ):
        _, reply_pin = pinned(name, section)
        assert message.FromString(reply_pin).SerializeToString(deterministic=True) == reply_pin


@pytest.mark.parametrize(
    "name", ["call-as-service-account.yaml", "plugin-calls-as-service-account.yaml"]
)
async def test_an_act_called_as_the_service_account_is_the_pinned_bytes(
    sidecar, name: str
) -> None:
    """An act called as its role's service account through
    `meridian.runs_as` reaches the sidecar as the bytes the fixture pins
    (W4.15, contract v21), with no `meridian-caller` metadata -- the
    sidecar's row and the bus row it forwards unchanged carry one message --
    and the pinned answers, made and prepared, come back as the dashboard
    gave them."""
    import json

    import meridian
    from meridian.v1 import sidecar_pb2

    fixture = yaml.safe_load((fixtures_root() / _find(name)).read_text(encoding="utf-8"))
    asked = fixture["request"]["fields"]
    request_pin = base64.b64decode(fixture["expected_proto_bytes_b64"]["request"])
    reply_pin = base64.b64decode(fixture["expected_proto_bytes_b64"]["reply"])
    (prepared,) = (case["reply_fields"] for case in fixture["cases"] if "reply_fields" in case)

    service, address = sidecar
    service.roles = (asked["role"],)
    plugin = await meridian.connect(address, heartbeat=False, roles=[])
    try:
        async with meridian.runs_as(asked["role"]) as act:
            service.service_account_answer = sidecar_pb2.CallAsServiceAccountReply.FromString(
                reply_pin
            )
            made = await act(
                asked["tool_name"], json.loads(asked["arguments_json"]), reason=asked["reason"]
            )
            service.service_account_answer = sidecar_pb2.CallAsServiceAccountReply(**prepared)
            held = await act(
                asked["tool_name"], asked["arguments_json"], reason=asked["reason"]
            )
    finally:
        await plugin.leave()

    for sent, carried in service.service_account_calls:
        assert sent.SerializeToString(deterministic=True) == request_pin
        assert carried == "", "sent as the plugin itself, for no person"
    assert made.SerializeToString(deterministic=True) == reply_pin
    assert made.outcome == fixture["reply"]["fields"]["outcome"] == "made"
    assert json.loads(made.answer_json) == json.loads(fixture["reply"]["fields"]["answer_json"])
    assert (held.outcome, held.prepared_call_id) == (
        "prepared",
        prepared["prepared_call_id"],
    )


async def test_an_order_proposed_and_a_date_asked_for_with_the_sdk_are_the_pinned_bytes(
    sidecar,
) -> None:
    """An order proposed through the SDK's typed operation -- its quantity
    and limit put on the wire by its own conversion, its enums by their
    names -- and a calendar's days and a settlement date asked for, each
    its dates given as dates, are the requests v22's fixtures pin (W11.1,
    W3.19, W3.20); and what the book and the calendars answer and deliver
    reads back whole as the SDK's."""
    from datetime import date

    import meridian
    from meridian.plugin.v1 import operations_pb2 as ops
    from meridian.v1 import book_pb2, reference_pb2

    def pinned(name: str, section: str = "request") -> tuple[dict[str, Any], bytes]:
        fixture = yaml.safe_load((fixtures_root() / _find(name)).read_text(encoding="utf-8"))
        return (
            fixture[section]["fields"],
            base64.b64decode(fixture["expected_proto_bytes_b64"][section]),
        )

    proposed, proposed_pin = pinned("propose-order.yaml")
    read, read_pin = pinned("read-calendar.yaml")
    asked, asked_pin = pinned("compute-date.yaml")

    service, address = sidecar
    service.roles = ("portfolio",)
    plugin = await meridian.connect(address, heartbeat=False, roles=[])
    try:
        limit = proposed["limit_price"]
        await plugin._acts.propose_order(
            account_id=proposed["account_id"],
            instrument_id=proposed["instrument_id"],
            sleeve=proposed["sleeve"],
            side=proposed["side"],
            quantity=Decimal(proposed["quantity"]),
            order_type=proposed["order_type"],
            limit_price=meridian.Money(Decimal(limit["amount"]), limit["currency_code"]),
            time_in_force=proposed["time_in_force"],
            decided_by=meridian.Actor(
                person=ops.PersonActor(subject=proposed["decided_by"]["person"]["subject"])
            ),
            customer_id=proposed["customer_id"],
            received_at_ns=int(proposed["received_at_ns"]),
            received_precision=proposed["received_precision"],
            idempotency_key=proposed["idempotency_key"],
        )
        await plugin._acts.read_calendar(
            calendar_id=read["calendar_id"],
            from_date=date.fromisoformat(read["from_date"]),
            to_date=date.fromisoformat(read["to_date"]),
        )
        await plugin._acts.compute_date(
            settlement=meridian.SettlementDateInputs(**asked["settlement"])
        )
    finally:
        await plugin.leave()

    by_type = {type(sent).__name__: sent for sent in service.operations.sent}
    for params, domain, pin in (
        ("ProposeOrderParams", book_pb2.ProposeOrderRequest, proposed_pin),
        ("ReadCalendarParams", reference_pb2.ReadCalendarRequest, read_pin),
        ("ComputeDateParams", reference_pb2.ComputeDateRequest, asked_pin),
    ):
        sent = domain.FromString(by_type[params].SerializeToString())
        assert sent.SerializeToString(deterministic=True) == pin, params

    # What the book and the calendars answer and deliver reads back whole.
    for name, section, message in (
        ("propose-order.yaml", "reply", ops.ProposeOrderResult),
        ("read-calendar.yaml", "reply", ops.ReadCalendarResult),
        ("compute-date.yaml", "reply", ops.ComputeDateResult),
        ("list-orders.yaml", "reply", ops.ListOrdersResult),
        ("list-trading-instructions.yaml", "reply", ops.ListTradingInstructionsResult),
        ("order-changed.yaml", "event", ops.OrderChangedEvent),
        ("placement-changed.yaml", "event", ops.PlacementChangedEvent),
        ("execution-recorded.yaml", "event", ops.ExecutionRecordedEvent),
        ("trading-instruction-changed.yaml", "event", ops.TradingInstructionChangedEvent),
        ("unplaced-fact-recorded.yaml", "event", ops.UnplacedFactRecordedEvent),
        ("locate-changed.yaml", "event", ops.LocateChangedEvent),
    ):
        fixture = yaml.safe_load((fixtures_root() / _find(name)).read_text(encoding="utf-8"))
        if section not in (fixture.get("expected_proto_bytes_b64") or {}):
            continue
        _, reply_pin = pinned(name, section)
        assert (
            message.FromString(reply_pin).SerializeToString(deterministic=True) == reply_pin
        ), name


def test_a_placements_change_requests_read_back_whole_as_the_sdks() -> None:
    """Approved 2026-10-13: the book's answer to a placement change carries
    the placement's own change requests (`change_requests`, 26), each with
    its PlacementChange. The pinned reply reads back whole as the SDK's, and
    a connectivity plugin reads the kind and the replace's new limit from it,
    never from the condition's reason."""
    import meridian
    from meridian.plugin.v1 import operations_pb2 as ops

    fixture = yaml.safe_load(
        (fixtures_root() / _find("request-placement-change.yaml")).read_text(encoding="utf-8")
    )
    pin = base64.b64decode(fixture["expected_proto_bytes_b64"]["reply"])
    reply = ops.RequestPlacementChangeResult.FromString(pin)
    assert reply.SerializeToString(deterministic=True) == pin
    (request,) = reply.placement.change_requests
    stated = fixture["reply"]["fields"]["placement"]["change_requests"][0]
    assert request.change_request_id == stated["change_request_id"]
    kind = ops.PlacementChangeKind.Name(request.placement_change.kind)
    assert kind == stated["placement_change"]["kind"] == "PLACEMENT_CHANGE_KIND_REPLACE"
    limit = stated["placement_change"]["limit_price"]
    assert meridian.as_money(request.placement_change.limit_price) == meridian.Money(
        Decimal(limit["amount"]), limit["currency_code"]
    )
    assert ops.ChangeRequestOutcome.Name(request.outcome) == stated["outcome"]
