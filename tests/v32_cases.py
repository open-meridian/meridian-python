"""A plugin's side of every case contract 32 adds to the role suites, each
through the SDK: instruments found by what a person typed (`find_instruments`,
the nine roles that read the instrument store), the subjects a dataset holds
paged (`list_dataset_subjects`, data and signal), and the four reports a
plugin's sidecar turns into an ask of the row's owner (a missing instrument,
a venue catalogue, a sync status, the external accounts): the plugin
reports, and the suites' recorder keeps the ask its sidecar sends after it.

`PRODUCERS` holds every one, which tests/order_path_cases.py's map carries
for tests/test_v22.py to run in each suite holding them, and the data
suite's producers in tests/test_lake.py and tests/test_role_kinds.py.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import meridian
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.suites import Recorder

Producer = Callable[[Recorder], Awaitable[None]]

AAPL = "INS-01JC32FIND0000000000000001"


async def finds_instruments_by_what_was_typed(recorder: Recorder) -> None:
    """What a person typed in the plugin's picker, asked of the instrument
    store, a page at most; the records found, in the store's order."""
    recorder.answer(
        "FindInstruments",
        lambda _: ops.FindInstrumentsResult(
            instruments=[ops.InstrumentRecord(instrument_id=AAPL, description="Apple Inc.")]
        ),
    )
    found = await recorder.find_instruments(query="AAP", limit=25)
    assert [record.instrument_id for record in found.instruments] == [AAPL]


async def lists_the_subjects_a_dataset_holds(recorder: Recorder) -> None:
    """A dataset's subjects, paged by the house pair: each page asked with
    the cursor the last one answered, until it answers none."""
    pages = {
        "": ops.ListDatasetSubjectsResult(
            subjects=[ops.DatasetSubject(subject=ops.SubjectRef(entity_id=AAPL))],
            next_cursor="c-2",
        ),
        "c-2": ops.ListDatasetSubjectsResult(),
    }
    recorder.answer("ListDatasetSubjects", lambda params: pages[params.cursor])
    cursor, held = "", []
    while True:
        page = await recorder.list_dataset_subjects(dataset="toy-1:daily", cursor=cursor)
        held.extend(subject.subject.entity_id for subject in page.subjects)
        if not page.next_cursor:
            break
        cursor = page.next_cursor
    assert held == [AAPL]


async def reports_a_missing_instrument(recorder: Recorder) -> None:
    """An identifier the deployment has no record of, reported as missed:
    its sidecar asks the instrument store to record the miss."""
    await recorder.report_missing_instrument(
        source="toy",
        identifiers=[meridian.Identifier(scheme="ticker", value="ZZZZ")],
        reason="not_found",
    )


async def reports_its_venue_catalogue(recorder: Recorder) -> None:
    """What the venue accepts, reported: its sidecar asks the conductor to
    record it."""
    await recorder.report_venue_catalogue(
        catalogue=meridian.VenueCatalogue(
            connectivity_instance_id="sim-1", venue_account_code="SIM-ACC-1"
        )
    )


async def reports_a_sync_status(recorder: Recorder) -> None:
    """How fresh the broker's data is, reported: its sidecar asks the
    street to record it."""
    await recorder.report_sync_status(
        source="toy", connection_healthy=True, last_synced_at_ns=1_760_000_000_000_000_000
    )


async def reports_its_external_accounts(recorder: Recorder) -> None:
    """The accounts its connection sees, reported: its sidecar asks the
    conductor to record them."""
    await recorder.report_external_accounts(
        accounts=[meridian.ExternalAccount(external_account_id="BRK-1", name="Brokerage")]
    )


PRODUCERS: dict[str, Producer] = {
    "finds-instruments-by-what-was-typed": finds_instruments_by_what_was_typed,
    "lists-the-subjects-a-dataset-holds": lists_the_subjects_a_dataset_holds,
    "asks-the-instrument-store-to-record-a-miss": reports_a_missing_instrument,
    "asks-the-conductor-to-record-its-venue-catalogue": reports_its_venue_catalogue,
    "asks-the-street-to-record-a-sync-status": reports_a_sync_status,
    "asks-the-conductor-to-record-its-external-accounts": reports_its_external_accounts,
}
