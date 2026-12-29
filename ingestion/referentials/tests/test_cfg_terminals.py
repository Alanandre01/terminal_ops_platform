"""Seed `cfg_terminals` : accord avec le générateur, le dictionnaire et les besoins des KPI, sans connexion à Snowflake.

Les tests dbt contrôlent la forme des valeurs (clé, vides, listes) ; ceux-ci contrôlent qu'elles sont les bonnes.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
PUBLISHED = ("terminal_id", "terminal_name", "port_unlocode", "source_system")


@pytest.fixture(scope="module")
def terminals() -> dict[str, dict[str, str]]:
    with (ROOT / "dbt" / "seeds" / "cfg_terminals.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    by_id = {row["terminal_id"]: row for row in rows}
    assert len(by_id) == len(rows)
    return by_id


def test_values_match_the_generator(terminals):
    config = pytest.importorskip("config")
    assert set(terminals) == set(config.TERMINALS)
    for terminal_id, expected in config.TERMINALS.items():
        row = terminals[terminal_id]
        assert row["source_system"] == f"TOS_{expected.tos.upper()}", terminal_id
        assert int(row["yard_capacity_teu"]) == expected.capacity_teu, terminal_id
        assert row["timezone"] == config.PARIS.key, terminal_id
        assert row["go_live_date"] == config.PERIOD_FIRST.isoformat(), terminal_id


def test_published_attributes_match_the_dictionary(terminals):
    text = (ROOT / "docs" / "semantic_dictionary.md").read_text(encoding="utf-8")
    section = text.split("\n## 2. Terminal\n", 1)[1].split("\n## 3.", 1)[0]
    documented = set(re.findall(r"^\| `(T\d)` \| `([^`]+)` \| `(\w+)` \| `(\w+)` \|$", section, flags=re.MULTILINE))
    assert documented == {tuple(row[name] for name in PUBLISHED) for row in terminals.values()}


def test_shift_hours_match_the_kpi_needs(terminals):
    text = (ROOT / "docs" / "kpi_data_needs.md").read_text(encoding="utf-8")
    section = text.split("\n## Configuration par terminal\n", 1)[1].split("\n## ", 1)[0]
    documented = {}
    for names, hours in re.findall(r"^\| (T\d(?:, T\d)*) \| ([^|]+) \|", section, flags=re.MULTILINE):
        for terminal_id in names.split(", "):
            documented[terminal_id] = [int(hour) for hour in re.findall(r"\d+", hours)]
    computed = {
        terminal_id: list(range(int(row["first_shift_start_hour"]), 24, int(row["shift_length_hours"])))
        for terminal_id, row in terminals.items()
    }
    assert computed == documented
