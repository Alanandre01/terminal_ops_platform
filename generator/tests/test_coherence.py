"""Critère 3 de l'issue n° 8 : les cinq règles de cohérence de docs/kpi_data_needs.md.

Les règles sont vérifiées sur les fichiers déposés, après résolution des versions comme le fera
la plateforme (dernier dépôt valide, dernière version de chaque ligne). Les lignes annulées par
une correction ne comptent pas.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

import pytest

import config as C
from tests.landing_reader import PARIS

TERMINALS = sorted(C.TERMINALS)
ENTRY_FROM = {"VESSEL", "GATE"}
P0 = C.local_midnight_utc(C.PERIOD_FIRST)
P_END = C.local_midnight_utc(C.PERIOD_LAST + timedelta(days=1))


def _moves(data, statuses=("DONE",)):
    return [m for m in data.moves.values() if m["status"] in statuses]


def _business_date(ts: int) -> date:
    return datetime.fromtimestamp(ts, PARIS).date()


@pytest.mark.parametrize("terminal", TERMINALS)
def test_rule1_container_leaves_the_yard_only_if_it_is_there(landing, terminal):
    data = landing[terminal]
    in_stock = {c["container"][:10] for c in data.initial_stock}
    by_container: dict[str, list[dict]] = defaultdict(list)
    for move in _moves(data, ("DONE", "IN_PROGRESS")):
        if move["container"]:
            by_container[move["container"][:10]].append(move)
    errors = []
    for key, moves in by_container.items():
        in_yard = key in in_stock
        entered_at = None
        for move in sorted(moves, key=lambda m: (m["start"], m["id"])):
            if move["origin"] in ENTRY_FROM and move["dest"] == "YARD":
                if in_yard:
                    errors.append((key, move["id"], "entrée d'un conteneur déjà en parc"))
                in_yard, entered_at = True, move["end"]
            elif move["origin"] == "YARD":
                if not in_yard or (entered_at is not None and entered_at > move["start"]):
                    errors.append((key, move["id"], "sortie ou transfert d'un conteneur absent du parc"))
                if move["dest"] != "YARD":
                    in_yard = False
    assert errors == []


@pytest.mark.parametrize("terminal", TERMINALS)
def test_rule2_quay_moves_between_berthing_and_departure(landing, terminal):
    data = landing[terminal]
    errors = []
    for move in _moves(data):
        if move["category"] not in C.QUAY_CATEGORIES or move["call"] is None:
            continue
        call = data.calls[move["call"]]
        if call["berthed"] is None or move["start"] < call["berthed"]:
            errors.append((move["id"], "avant l'accostage"))
        if call["departed"] is not None and move["end"] > call["departed"]:
            errors.append((move["id"], "après le départ"))
    assert errors == []


@pytest.mark.parametrize("terminal", TERMINALS)
def test_rule3_no_move_by_equipment_under_downtime(landing, terminal):
    data = landing[terminal]
    downs: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for down in data.downtimes.values():
        if not down["ambiguous"]:
            downs[down["che"]].append((down["start"], down["end"] if down["end"] is not None else 2 ** 40))
    errors = []
    checked = 0
    for move in _moves(data, ("DONE",)):
        if move["che"] is None or move["ambiguous"]:
            continue
        checked += 1
        for start, end in downs[move["che"]]:
            if move["start"] < end and move["end"] > start:
                errors.append((move["id"], move["che"]))
                break
    assert checked > 50000
    assert errors == []


@pytest.mark.parametrize("terminal", TERMINALS)
def test_rule4_stock_stays_under_capacity(landing, terminal):
    data = landing[terminal]
    capacity = C.TERMINALS[terminal].capacity_teu
    occupancy = [data.yard[day]["teu"] / capacity for day in C.period_days()]
    assert max(occupancy) <= C.HARD_CAP_OCCUPANCY
    assert min(occupancy) >= C.OCCUPANCY_RANGE[0]
    upper = C.T4_PEAK_OCCUPANCY + 0.01 if terminal == "T4" else C.OCCUPANCY_RANGE[1]
    assert max(occupancy) <= upper
    if terminal == "T4":
        peak_day = C.period_days()[occupancy.index(max(occupancy))]
        assert abs((peak_day - C.T4_PEAK_DAY).days) <= 3
        assert max(occupancy) >= 0.86


@pytest.mark.parametrize("terminal", TERMINALS)
def test_rule5_calls_at_berth_at_both_ends_of_the_period(run_a, landing, terminal):
    from tests.landing_reader import normalize_call, read_records

    data = landing[terminal]
    first = data.files[(C.PERIOD_FIRST, "vessel_calls")]
    calls = [normalize_call(r, data.tos) for r in read_records(first.path, data.tos)]
    at_berth_start = [c for c in calls if c["berthed"] is not None and c["berthed"] < P0
                      and (c["departed"] is None or c["departed"] >= P0)]
    low, high = C.TERMINALS[terminal].at_berth_oct1
    assert low <= len(at_berth_start) <= high

    last = data.files[(C.PERIOD_LAST, "vessel_calls")]
    calls = [normalize_call(r, data.tos) for r in read_records(last.path, data.tos)]
    not_departed = [c for c in calls if c["berthed"] is not None and c["departed"] is None]
    assert 1 <= len(not_departed) <= C.TERMINALS[terminal].max_at_berth


@pytest.mark.parametrize("terminal", TERMINALS)
def test_yard_check_equals_previous_stock_plus_entries_minus_exits(landing, terminal):
    data = landing[terminal]
    teu = {code: value for code, value, _ in C.ISO_TYPES}
    count = len(data.initial_stock)
    total = sum(teu[c["iso"]] for c in data.initial_stock)
    delta_count: dict[date, int] = defaultdict(int)
    delta_teu: dict[date, float] = defaultdict(float)
    for move in _moves(data):
        sign = (move["dest"] == "YARD") - (move["origin"] == "YARD")
        if sign:
            day = _business_date(move["end"])
            delta_count[day] += sign
            delta_teu[day] += sign * teu[move["iso"]]
    for day in C.period_days():
        count += delta_count[day]
        total += delta_teu[day]
        assert data.yard[day]["count"] == count, day
        assert abs(data.yard[day]["teu"] - total) < 0.01, day


@pytest.mark.parametrize("terminal", TERMINALS)
def test_quay_crane_works_one_call_at_a_time(landing, terminal):
    spans: dict[str, dict[str, list[int]]] = defaultdict(dict)
    for move in _moves(landing[terminal]):
        if move["category"] in C.QUAY_CATEGORIES and move["call"] and move["che"]:
            span = spans[move["che"]].setdefault(move["call"], [move["start"], move["end"]])
            span[0], span[1] = min(span[0], move["start"]), max(span[1], move["end"])
    for crane, calls in spans.items():
        ordered = sorted(calls.values())
        for previous, current in zip(ordered, ordered[1:]):
            assert previous[1] <= current[0], crane


@pytest.mark.parametrize("terminal", TERMINALS)
def test_berth_time_between_10_and_48_hours(landing, terminal):
    for call in landing[terminal].calls.values():
        if call["berthed"] is not None and call["departed"] is not None:
            hours = (call["departed"] - call["berthed"]) / 3600
            assert C.BERTH_MIN_HOURS <= hours <= C.BERTH_MAX_HOURS, call["id"]
