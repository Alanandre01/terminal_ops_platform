"""Critère 2 de l'issue n° 8 et accord d'interface : dépôts, noms, manifestes, versions, délais."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

import pytest

import config as C
from tests.landing_reader import PARIS, TOS_OF, beta_time

FEEDS = {"moves", "vessel_calls", "equipment", "downtimes", "yard_check"}
NAME = re.compile(r"^(T[1-4])_(moves|vessel_calls|equipment|downtimes|yard_check|initial_stock|manifest)"
                  r"_(\d{8})_v(\d{2})\.(csv|jsonl|json)$")


def _deposited(manifest: dict) -> datetime:
    return datetime.fromtimestamp(beta_time(manifest["deposited_at_utc"]), PARIS)


def _v01(data, day: date) -> dict:
    return next(m for path, m in data.manifests if m["business_date"] == day.isoformat() and m["version"] == 1)


@pytest.mark.parametrize("terminal", sorted(C.TERMINALS))
def test_five_files_and_a_manifest_every_day(landing, terminal):
    data = landing[terminal]
    days = {m["business_date"] for _p, m in data.manifests if m["version"] == 1}
    assert days == {d.isoformat() for d in C.period_days()}
    for _path, manifest in data.manifests:
        if manifest["version"] != 1:
            continue
        feeds = {entry["feed"] for entry in manifest["files"]}
        expected = FEEDS | ({"initial_stock"} if manifest["business_date"] == "2026-10-01" else set())
        assert feeds == expected, manifest["business_date"]


@pytest.mark.parametrize("terminal", sorted(C.TERMINALS))
def test_every_file_follows_the_naming_rule_and_belongs_to_a_manifest(run_a, landing, terminal):
    tos = TOS_OF[terminal]
    listed = {entry["name"] for _p, m in landing[terminal].manifests for entry in m["files"]}
    base = run_a / "landing" / f"tos={tos}" / f"terminal={terminal}"
    for path in base.rglob("*"):
        if not path.is_file():
            continue
        match = NAME.match(path.name)
        assert match, path.name
        assert match.group(1) == terminal
        folder_day = path.parent.name.split("=")[1].replace("-", "")
        assert match.group(3) == folder_day
        extension = match.group(5)
        if match.group(2) == "manifest":
            assert extension == "json"
        else:
            assert extension == C.EXTENSION[tos]
            assert path.name in listed


def test_manifests_match_their_files_except_the_refused_deposit(landing):
    invalid = [(path.name, problem) for data in landing.values() for path, problem in data.invalid_manifests]
    assert invalid == [("T1_manifest_20261021_v01.json", "SHA-256 faux : T1_moves_20261021_v01.csv")]


def test_refused_deposit_is_followed_by_a_complete_v02_two_hours_later(landing):
    data = landing["T1"]
    day = C.REFUSED_DEPOSIT[1]
    manifests = {m["version"]: m for _p, m in data.manifests if m["business_date"] == day.isoformat()}
    assert set(manifests) == {1, 2}
    assert {e["feed"] for e in manifests[2]["files"]} == FEEDS
    delay = beta_time(manifests[2]["deposited_at_utc"]) - beta_time(manifests[1]["deposited_at_utc"])
    assert delay == 2 * 3600
    assert data.files[(day, "moves")].version == 2


def test_late_day_is_delivered_in_v01_within_seven_days(landing):
    terminal, day, delivered = C.LATE_DAY
    manifest = _v01(landing[terminal], day)
    deposited = _deposited(manifest)
    assert deposited.date() == delivered
    assert deposited > datetime(day.year, day.month, day.day, tzinfo=PARIS) + timedelta(days=1, hours=8)
    assert deposited.date() <= day + timedelta(days=7)


def test_deposit_times(landing):
    late = {(t, d) for t, d, _ in C.LATE_DEPOSITS} | {(C.LATE_DAY[0], C.LATE_DAY[1])}
    for terminal, data in landing.items():
        for day in C.period_days():
            deposited = _deposited(_v01(data, day))
            next_day = day + timedelta(days=1)
            if (terminal, day) in late:
                assert deposited > datetime(next_day.year, next_day.month, next_day.day, 4, tzinfo=PARIS)
            else:
                assert deposited.date() == next_day
                assert (0, 30) <= (deposited.hour, deposited.minute) < (3, 30), (terminal, day)
    for terminal, day, local in C.LATE_DEPOSITS:
        assert _deposited(_v01(landing[terminal], day)).replace(tzinfo=None) == local


def test_gamma_rectifications(landing):
    data = landing["T4"]
    for terminal, day, feed, version, deposit_day in C.RECTIFICATIONS:
        manifest = next(m for _p, m in data.manifests
                        if m["business_date"] == day.isoformat() and m["version"] == version)
        assert [e["feed"] for e in manifest["files"]] == [feed]
        assert _deposited(manifest).date() == deposit_day
        assert data.files[(day, feed)].version == version


def test_manifest_layout(run_a):
    path = run_a / "landing/tos=gamma/terminal=T4/date=2026-10-05/T4_manifest_20261005_v01.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert list(manifest) == ["tos", "terminal", "business_date", "version", "period_start_utc",
                              "period_end_utc", "deposited_at_utc", "files"]
    assert manifest["period_start_utc"] == "2026-10-04T22:00:00Z"
    assert manifest["period_end_utc"] == "2026-10-05T22:00:00Z"
    assert list(manifest["files"][0]) == ["name", "feed", "row_count", "size_bytes", "sha256"]
