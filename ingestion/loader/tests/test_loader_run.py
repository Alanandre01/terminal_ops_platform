"""Déroulé d'un run avec un faux `landing/` et un faux Snowflake."""

from datetime import date

import pytest
from loader_fixtures import alpha_deposit

from ingestion.loader.journal import FAILED, LOADED, REFUSED, LoadMismatch, LogRow
from ingestion.loader.run import RunStopped, candidates, run_date


class FakeSink:
    def __init__(self, fail_with: Exception | None = None):
        self.loaded, self.logged, self.fail_with = [], [], fail_with

    def load(self, deposit, checks):
        if self.fail_with:
            raise self.fail_with
        self.loaded.append(deposit.ref.path)
        return [LogRow(c.listed.name, c.listed.feed, LOADED, rows_expected=c.listed.row_count,
                       rows_loaded=c.listed.row_count) for c in checks]

    def log(self, ref, deposited_at, rows):
        self.logged.append((ref.path, [r.status for r in rows], rows))


def run(store, day, processed=None, sink=None):
    processed = set() if processed is None else processed
    return run_date(day, sorted(store), processed, store.get, sink), processed


def test_deposit_after_the_run_hour_waits_for_the_next_run():
    store = {}
    # Journée du 6 octobre de T2, déposée le 7 à 5 h 10 (heure de Paris), après l'heure limite.
    path = alpha_deposit("T2", "2026-10-06", 1, "2026-10-07T03:10:00Z", store)
    sink = FakeSink()
    outcomes, processed = run(store, date(2026, 10, 6), sink=sink)
    assert outcomes == [] and sink.loaded == []
    outcomes, _ = run(store, date(2026, 10, 7), processed, sink)
    assert [o.status for o in outcomes] == [LOADED] and sink.loaded == [path]


def test_processed_manifests_are_not_loaded_twice():
    store = {}
    alpha_deposit("T1", "2026-10-05", 1, "2026-10-06T00:30:00Z", store)
    sink = FakeSink()
    _, processed = run(store, date(2026, 10, 5), sink=sink)
    outcomes, _ = run(store, date(2026, 10, 6), processed, sink)
    assert outcomes == [] and len(sink.loaded) == 1


def test_refused_v01_then_v02_loaded_in_order():
    store = {}
    v01 = alpha_deposit("T1", "2026-10-21", 1, "2026-10-22T00:40:00Z", store, sha_override={"moves": "0" * 64})
    v02 = alpha_deposit("T1", "2026-10-21", 2, "2026-10-22T01:40:00Z", store)
    sink = FakeSink()
    outcomes, _ = run(store, date(2026, 10, 21), sink=sink)
    assert [(o.ref.path, o.status) for o in outcomes] == [(v01, REFUSED), (v02, LOADED)]
    path, statuses, rows = sink.logged[0]
    assert path == v01 and set(statuses) == {REFUSED}
    moves = next(r for r in rows if r.feed == "moves")
    assert moves.reason == "SHA-256 différent du manifeste" and moves.expected == "0" * 64
    other = next(r for r in rows if r.feed == "equipment")
    assert other.reason == "dépôt refusé à cause de : T1_moves_20261021_v01.csv"


def test_deposit_after_seven_days_is_refused_with_its_reason():
    store = {}
    alpha_deposit("T1", "2026-10-05", 2, "2026-10-13T08:00:00Z", store, feeds=("moves",))
    sink = FakeSink()
    outcomes, _ = run(store, date(2026, 10, 13), sink=sink)
    [row] = outcomes[0].rows
    assert outcomes[0].status == REFUSED and row.reason.startswith("dépôt hors délai")
    assert (row.expected, row.observed) == ("au plus tard le 2026-10-12", "2026-10-13")


def test_candidates_skip_future_days_and_other_files():
    store = {}
    alpha_deposit("T1", "2026-10-05", 1, "2026-10-06T00:30:00Z", store)
    alpha_deposit("T1", "2026-10-07", 1, "2026-10-08T00:30:00Z", store)
    refs = candidates(sorted(store) + ["_truth/anomalies.csv"], set(), date(2026, 10, 6))
    assert [r.business_date for r in refs] == [date(2026, 10, 5)]


def test_dry_run_checks_without_loading_or_logging():
    store = {}
    alpha_deposit("T1", "2026-10-05", 1, "2026-10-06T00:30:00Z", store)
    outcomes, processed = run(store, date(2026, 10, 5), sink=None)
    assert [o.status for o in outcomes] == ["CHECKED"] and processed == set()
    assert [r.feed for r in outcomes[0].rows] == ["moves", "vessel_calls", "equipment", "downtimes", "yard_check"]


def test_count_mismatch_stops_the_run_and_is_logged_as_failed():
    store = {}
    alpha_deposit("T1", "2026-10-05", 1, "2026-10-06T00:30:00Z", store)
    alpha_deposit("T2", "2026-10-05", 1, "2026-10-06T00:30:00Z", store)
    rows = [LogRow("T1_moves_20261005_v01.csv", "moves", FAILED, "écart", "2", "0", 2, 0)]
    sink = FakeSink(fail_with=LoadMismatch(rows))
    with pytest.raises(RunStopped) as stop:
        run(store, date(2026, 10, 5), sink=sink)
    assert stop.value.outcome.status == FAILED and len(sink.logged) == 1
