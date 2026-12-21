"""Lecture et cohérence des manifestes."""

from datetime import UTC, date, datetime

import pytest
from loader_fixtures import alpha_file, manifest

from ingestion.loader.deposit import ManifestError, parse_manifest_path, read_deposit

PATH = "tos=alpha/terminal=T1/date=2026-10-05/T1_manifest_20261005_v01.json"
DAILY = {f: alpha_file(f) for f in ("moves", "vessel_calls", "equipment", "downtimes", "yard_check")}


def test_manifest_path_is_recognised():
    ref = parse_manifest_path(PATH)
    assert (ref.tos, ref.terminal, ref.business_date, ref.version) == ("alpha", "T1", date(2026, 10, 5), 1)
    assert ref.directory == "tos=alpha/terminal=T1/date=2026-10-05"


@pytest.mark.parametrize("path", [
    "tos=alpha/terminal=T1/date=2026-10-05/T1_moves_20261005_v01.csv",  # pas un manifeste
    "tos=beta/terminal=T1/date=2026-10-05/T1_manifest_20261005_v01.json",  # T1 n'est pas Beta
    "tos=alpha/terminal=T1/date=2026-10-05/T1_manifest_20261006_v01.json",  # date du nom différente
    "_truth/anomalies.csv",
])
def test_other_paths_are_not_manifests(path):
    assert parse_manifest_path(path) is None


def test_complete_deposit_is_read():
    deposit = read_deposit(parse_manifest_path(PATH), manifest("alpha", "T1", "2026-10-05", 1, "2026-10-06T00:42:10Z", DAILY))
    assert deposit.deposited_at_utc == datetime(2026, 10, 6, 0, 42, 10, tzinfo=UTC)
    assert [f.feed for f in deposit.files] == list(DAILY)
    assert deposit.files[0].path == "tos=alpha/terminal=T1/date=2026-10-05/T1_moves_20261005_v01.csv"


def test_v01_without_a_feed_is_refused():
    files = {k: v for k, v in DAILY.items() if k != "downtimes"}
    with pytest.raises(ManifestError, match="incomplet"):
        read_deposit(parse_manifest_path(PATH), manifest("alpha", "T1", "2026-10-05", 1, "2026-10-06T00:42:10Z", files))


def test_rectification_may_list_a_single_feed():
    path = PATH.replace("_v01", "_v02")
    raw = manifest("alpha", "T1", "2026-10-05", 2, "2026-10-07T10:00:00Z", {"moves": DAILY["moves"]})
    assert [f.feed for f in read_deposit(parse_manifest_path(path), raw).files] == ["moves"]


def test_manifest_disagreeing_with_its_location_is_refused():
    raw = manifest("alpha", "T2", "2026-10-05", 1, "2026-10-06T00:42:10Z", DAILY)
    with pytest.raises(ManifestError, match="terminal") as error:
        read_deposit(parse_manifest_path(PATH), raw)
    assert (error.value.expected, error.value.observed) == ("T1", "T2")


def test_initial_stock_only_on_the_first_day():
    files = dict(DAILY, initial_stock=alpha_file("initial_stock"))
    with pytest.raises(ManifestError, match="stock initial"):
        read_deposit(parse_manifest_path(PATH), manifest("alpha", "T1", "2026-10-05", 1, "2026-10-06T00:42:10Z", files))


def test_first_day_v01_needs_the_initial_stock():
    path = "tos=alpha/terminal=T1/date=2026-10-01/T1_manifest_20261001_v01.json"
    with pytest.raises(ManifestError, match="incomplet"):
        read_deposit(parse_manifest_path(path), manifest("alpha", "T1", "2026-10-01", 1, "2026-10-02T00:42:10Z", DAILY))


def test_unreadable_manifest_is_refused():
    with pytest.raises(ManifestError, match="illisible"):
        read_deposit(parse_manifest_path(PATH), b"{not json")
