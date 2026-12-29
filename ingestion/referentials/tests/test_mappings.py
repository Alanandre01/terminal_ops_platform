"""Mapping des champs et des codes : contrôles locaux, sans connexion à Snowflake.

- Seeds `mapping_*` : clés uniques, version commune, et accord avec les codes que le générateur écrit.
- `docs/mapping/field_mapping.csv` : aucune colonne source oubliée, aucun champ du dictionnaire sans origine.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import pytest

from ingestion.loader import contract

ROOT = Path(__file__).resolve().parents[3]
SEEDS = ROOT / "dbt" / "seeds"
MAPPING_SEEDS = ("mapping_move_categories", "mapping_move_statuses", "mapping_locations")
SYSTEMS = {"alpha": "TOS_ALPHA", "beta": "TOS_BETA"}

# Noms internes du générateur dont le nom canonique diffère (generator/SPEC.md, section 4).
CANONICAL_NAMES = {"YARD_SHIFT": "YARD_MOVE", "GATE_IN": "RECEIVAL", "GATE_OUT": "DELIVERY", "DONE": "COMPLETED"}

FEEDS = ("moves", "vessel_calls", "initial_stock")
# Entités alimentées par les flux de cette table, avec leur section dans le dictionnaire.
ENTITIES = {"Vessel Call": "## 3. Vessel Call", "Move": "## 4. Move", "Container": "## 5. Container"}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def seed(name: str) -> list[dict[str, str]]:
    return read_csv(SEEDS / f"{name}.csv")


@pytest.fixture(scope="module")
def fields() -> list[dict[str, str]]:
    return read_csv(ROOT / "docs" / "mapping" / "field_mapping.csv")


def dictionary_columns(heading: str) -> set[str]:
    """Colonnes du premier tableau `| Colonne |` d'une section du dictionnaire."""
    text = (ROOT / "docs" / "semantic_dictionary.md").read_text(encoding="utf-8")
    table = text.split(f"\n{heading}\n", 1)[1].split("| Colonne |", 1)[1].split("\n\n", 1)[0]
    return set(re.findall(r"^\| `(\w+)` \|", table, flags=re.MULTILINE))


# ---------------------------------------------------------------- seeds
@pytest.mark.parametrize("name", MAPPING_SEEDS)
def test_seed_keys_are_unique(name):
    keys = [(r["source_system"], r["source_code"], r.get("restow_flag")) for r in seed(name)]
    assert len(keys) == len(set(keys))


def test_seeds_share_one_version():
    assert len({r["mapping_version"] for name in MAPPING_SEEDS for r in seed(name)}) == 1


def test_restow_flag_is_filled_for_beta_only():
    for row in seed("mapping_move_categories"):
        assert (row["restow_flag"] in ("true", "false")) == (row["source_system"] == "TOS_BETA"), row


@pytest.mark.parametrize("name, codes, target", [
    ("mapping_move_statuses", "MOVE_STATUS", "move_status"),
    ("mapping_locations", "LOCATIONS", "location"),
])
def test_status_and_location_seeds_match_the_generator(name, codes, target):
    writers = pytest.importorskip("writers")
    expected = {(system, code, CANONICAL_NAMES.get(internal, internal))
                for tos, system in SYSTEMS.items() for internal, code in getattr(writers, codes)[tos].items()}
    assert {(r["source_system"], r["source_code"], r[target]) for r in seed(name)} == expected


def test_category_seed_matches_the_generator():
    writers = pytest.importorskip("writers")
    expected = {("TOS_ALPHA", code, "", CANONICAL_NAMES.get(internal, internal))
                for internal, code in writers.MOVE_CODES["alpha"].items()}
    expected |= {("TOS_BETA", code, "false", CANONICAL_NAMES.get(internal, internal))
                 for internal, code in writers.MOVE_CODES["beta"].items()}
    expected |= {("TOS_BETA", code, "true", "RESTOW") for code in ("DS", "LD")}
    rows = seed("mapping_move_categories")
    assert {(r["source_system"], r["source_code"], r["restow_flag"], r["move_category"]) for r in rows} == expected


# ---------------------------------------------------------------- field_mapping.csv
def test_every_source_column_is_mapped_or_discarded(fields):
    expected = {("TOS_BETA", feed, name) for feed in FEEDS for name in contract.BETA_KEYS[feed]}
    for feed in FEEDS:
        names = contract.CSV_COLUMNS[("alpha", feed)] + contract.KNOWN_ADDED_COLUMNS.get(("alpha", feed), ())
        expected |= {("TOS_ALPHA", feed, name) for name in names}
    assert {(r["source_system"], r["source_feed"], r["source_field"]) for r in fields if r["source_field"]} == expected


@pytest.mark.parametrize("system", SYSTEMS.values())
@pytest.mark.parametrize("entity", ENTITIES)
def test_every_dictionary_field_has_an_origin(fields, entity, system):
    found = {r["canonical_field"] for r in fields if r["source_system"] == system and r["entity"] == entity}
    assert found == dictionary_columns(ENTITIES[entity]) | {"source_record_id"}


def test_status_and_reason_are_consistent(fields):
    for row in fields:
        assert row["status"] in {"mapped", "technical", "discarded"}, row
        assert row["rule"], row
        assert bool(row["entity"] and row["canonical_field"]) == (row["status"] == "mapped"), row


def test_pairs_are_unique(fields):
    pairs = [(r["source_system"], r["source_feed"], r["source_field"], r["entity"], r["canonical_field"])
             for r in fields]
    assert len(pairs) == len(set(pairs))
