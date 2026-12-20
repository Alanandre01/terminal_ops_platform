"""Critère 4 de l'issue n° 8 : la journée du 25 octobre couvre 25 heures (ADR 002)."""

from __future__ import annotations

from datetime import date, datetime

import pytest

import config as C
from tests.landing_reader import UTC, beta_time

DAY = C.AMBIGUOUS_DAY
START = int(datetime(2026, 10, 24, 22, tzinfo=UTC).timestamp())
END = int(datetime(2026, 10, 25, 23, tzinfo=UTC).timestamp())


@pytest.mark.parametrize("terminal", sorted(C.TERMINALS))
def test_manifest_period_lasts_25_hours(landing, terminal):
    manifest = next(m for _p, m in landing[terminal].manifests
                    if m["business_date"] == DAY.isoformat() and m["version"] == 1)
    assert manifest["period_start_utc"] == "2026-10-24T22:00:00Z"
    assert manifest["period_end_utc"] == "2026-10-25T23:00:00Z"
    assert beta_time(manifest["period_end_utc"]) - beta_time(manifest["period_start_utc"]) == 25 * 3600


@pytest.mark.parametrize("terminal", ["T3", "T4"])
def test_moves_fill_the_25th_hour(landing, terminal):
    """Beta et Gamma : le fichier du 25 octobre contient des mouvements finis de 22 h à 23 h UTC."""
    from tests.landing_reader import normalize_move, read_records

    data = landing[terminal]
    path = data.files[(DAY, "moves")].path
    done = [normalize_move(r, data.tos) for r in read_records(path, data.tos)]
    done = [m for m in done if m["status"] == "DONE" and m["version"] == 1]
    # Une v1 Beta peut porter une fin décalée de 20 minutes au plus (SPEC.md, section 6).
    assert all(START - 1200 <= m["end"] < END + 1200 for m in done)
    assert sum(START <= m["end"] < END for m in done) > 0.99 * len(done)
    assert len([m for m in done if m["end"] >= END - 3600]) > 20


@pytest.mark.parametrize("terminal", ["T1", "T2"])
def test_alpha_moves_cross_the_repeated_hour(landing, terminal):
    """Au moins 20 mouvements commencés pendant la première occurrence, finis pendant la seconde."""
    crossing = [m for m in landing[terminal].moves.values()
                if m["status"] == "DONE" and m["raw_start"].startswith("2026-10-25 02:")
                and m["raw_end"].startswith("2026-10-25 02:") and m["raw_end"] < m["raw_start"]]
    assert len(crossing) >= C.AMBIGUOUS_MIN_MOVES
    for move in crossing:
        assert 0 < move["end"] - move["start"] < 3600  # ADR 002 : fin lue en heure d'hiver


@pytest.mark.parametrize("terminal", ["T1", "T2"])
def test_alpha_breakdown_covers_the_repeated_hour(landing, terminal):
    covering = [d for d in landing[terminal].downtimes.values()
                if d["kind"] == "BREAKDOWN" and d["raw_start"] < "2026-10-25 02:00:00"
                and d["raw_end"] > "2026-10-25 03:00:00" and d["raw_start"] >= "2026-10-24"]
    assert covering


def test_alpha_moves_on_both_occurrences(landing):
    """Des mouvements ont lieu pendant les deux occurrences de 2 h à 3 h (vérité terrain)."""
    import simulation

    truth = simulation.simulate("T1", 42)
    first = int(datetime(2026, 10, 25, 0, tzinfo=UTC).timestamp())
    second = first + 3600
    in_first = [m for m in truth.moves if m.start is not None and first <= m.start < second]
    in_second = [m for m in truth.moves if m.start is not None and second <= m.start < second + 3600]
    assert len(in_first) > 50 and len(in_second) > 50


def test_volume_of_the_long_day(landing):
    """Le 25 octobre (dimanche, 25 heures) garde un volume de dimanche majoré de 25/24."""
    data = landing["T1"]
    counts: dict[date, int] = {}
    for move in data.moves.values():
        if move["status"] == "DONE":
            day = datetime.fromtimestamp(move["end"], C.PARIS).date()
            counts[day] = counts.get(day, 0) + 1
    sundays = [counts[d] for d in C.period_days() if d.weekday() == 6 and d != DAY]
    assert counts[DAY] > 0.8 * min(sundays)
