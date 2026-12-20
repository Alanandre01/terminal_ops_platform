"""Volumes et répartition des catégories (SPEC.md, section 2)."""

from __future__ import annotations

from collections import Counter

import pytest

import config as C

SHARES = {"LOAD": 0.22, "DISCHARGE": 0.22, "RESTOW": 0.02, "YARD_SHIFT": 0.20, "GATE_IN": 0.17, "GATE_OUT": 0.17}


@pytest.mark.parametrize("terminal", sorted(C.TERMINALS))
def test_daily_volume_close_to_target(landing, terminal):
    done = [m for m in landing[terminal].moves.values() if m["status"] == "DONE"]
    per_day = len(done) / C.PERIOD_DAYS
    target = C.TERMINALS[terminal].base_moves * 0.956
    assert abs(per_day / target - 1) < 0.10, per_day


@pytest.mark.parametrize("terminal", sorted(C.TERMINALS))
def test_category_shares(landing, terminal):
    done = [m for m in landing[terminal].moves.values() if m["status"] == "DONE"]
    counts = Counter(m["category"] for m in done)
    for category, share in SHARES.items():
        assert abs(counts[category] / len(done) - share) < 0.04, category


def test_equipment_history(landing):
    def codes(terminal, day):
        return {e["code"] for e in landing[terminal].equipment[day]}

    from datetime import date

    assert "STS-7" not in codes("T3", date(2026, 10, 18)) and "STS-7" in codes("T3", date(2026, 10, 19))
    assert "SC27" in codes("T1", date(2026, 11, 1)) and "SC27" not in codes("T1", date(2026, 11, 2))
    assert "SC41" not in codes("T2", date(2026, 11, 1)) and "SC41" in codes("T2", date(2026, 11, 2))
    assert "CAVALIER_16" in codes("T4", date(2026, 11, 19)) and "CAVALIER_16" not in codes("T4", date(2026, 11, 20))
