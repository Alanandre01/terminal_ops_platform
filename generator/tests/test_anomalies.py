"""Anomalies de SPEC.md, section 8, et leur trace dans _truth/anomalies.csv."""

from __future__ import annotations

import json
from collections import Counter

import pytest

import config as C
from isocodes import is_valid_container
from tests.landing_reader import canonical_container, read_records

EXPECTED_TYPES = {"duplicate_line", "beta_version", "ambiguous_hour", "bad_check_digit", "quay_move_without_call",
                  "rectification_modified", "rectification_removed", "rectification_added", "added_column",
                  "late_day", "refused_deposit", "late_deposit", "alpha_correction"}


def test_every_anomaly_type_is_recorded(anomalies):
    assert set(Counter(a["anomaly_type"] for a in anomalies)) == EXPECTED_TYPES
    assert list(anomalies[0]) == ["anomaly_type", "terminal", "business_date", "file_name", "record_id", "detail"]


def test_file_level_anomalies_have_no_record_id(anomalies):
    for anomaly in anomalies:
        if anomaly["anomaly_type"] in {"late_day", "refused_deposit", "late_deposit", "added_column"}:
            assert anomaly["record_id"] == ""
    late = [a for a in anomalies if a["anomaly_type"] == "late_deposit"]
    assert len(late) == len(C.LATE_DEPOSITS)


def test_recorded_files_exist(run_a, anomalies):
    names = {p.name for p in run_a.glob("landing/**/*.*")}
    assert {a["file_name"] for a in anomalies} <= names


def test_beta_exact_duplicates_match_the_truth(run_a, anomalies):
    expected = Counter((a["file_name"], a["record_id"]) for a in anomalies if a["anomaly_type"] == "duplicate_line")
    found = Counter()
    for path in run_a.glob("landing/tos=beta/**/T3_moves_*.jsonl"):
        lines = Counter(path.read_text(encoding="utf-8").splitlines())
        for line, count in lines.items():
            if count > 1:
                found[(path.name, json.loads(line)["event_id"])] += count - 1
    assert found == expected
    total_lines = sum(1 for p in run_a.glob("landing/tos=beta/**/T3_moves_*.jsonl") for _ in p.open())
    assert 0.003 < sum(expected.values()) / total_lines < 0.007


def _container_text(raw: dict, tos: str) -> str | None:
    if tos == "alpha":
        return raw["container_no"]
    if tos == "beta":
        return (raw["container"] or {}).get("number")
    return raw["NUM_CONTENEUR"]


@pytest.mark.parametrize("terminal", sorted(C.TERMINALS))
def test_invalid_check_digits_are_all_recorded(landing, anomalies, terminal):
    data = landing[terminal]
    recorded = {a["record_id"] for a in anomalies if a["terminal"] == terminal}
    invalid, lines = 0, 0
    for (day, feed), deposit in data.files.items():
        if feed != "moves":
            continue
        for raw in read_records(deposit.path, data.tos):
            number = canonical_container(_container_text(raw, data.tos))
            if number is None:
                continue
            lines += 1
            if not is_valid_container(number):
                invalid += 1
                record_id = raw.get("move_id") or raw.get("event_id") or raw.get("NUM_MVT")
                assert record_id in recorded, (deposit.path.name, record_id)
    assert 0.001 < invalid / lines < 0.005


def test_gamma_quay_moves_without_call(landing):
    moves = [m for m in landing["T4"].moves.values() if m["category"] in C.QUAY_CATEGORIES]
    without = [m for m in moves if m["call"] is None and m["che"] is not None]
    assert 0.005 < len(without) / len(moves) < 0.015


def test_alpha_corrections_cancel_and_replace(landing):
    data = landing["T1"]
    replacements = [m for m in data.moves.values() if m["corrected_from"]]
    assert replacements
    for replacement in replacements:
        original = data.moves[replacement["corrected_from"]]
        assert original["status"] == "CANCELLED"
        assert original["day"] == replacement["day"]
        assert int(replacement["id"]) > int(original["id"])


def test_beta_versions_rates(landing):
    data = landing["T3"]
    versions = Counter(m["version"] for m in data.moves.values() if m["status"] == "DONE")
    done = sum(versions.values())
    assert 0.015 < (versions[2] + versions[3]) / done < 0.025
    assert 0.0008 < versions[3] / done < 0.004
    assert any(c["version"] == 2 for c in data.calls.values())


def test_gamma_rectification_counts(run_a):
    base = run_a / "landing/tos=gamma/terminal=T4"
    for _terminal, day, feed, version, _deposit in C.RECTIFICATIONS:
        folder = base / f"date={day.isoformat()}"
        v01 = {tuple(r.values()) for r in read_records(folder / f"T4_{feed}_{day:%Y%m%d}_v01.csv", "gamma")}
        last = {tuple(r.values()) for r in
                read_records(folder / f"T4_{feed}_{day:%Y%m%d}_v{version:02d}.csv", "gamma")}
        ids_v01 = {row[0] for row in v01}
        ids_last = {row[0] for row in last}
        assert ids_v01 - ids_last, "au moins une ligne retirée"
        assert ids_last - ids_v01, "au moins une ligne ajoutée"
        assert {row for row in v01 if row[0] in ids_last} - last, "au moins une ligne modifiée"
