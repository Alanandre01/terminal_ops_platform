"""Contrat ODCS et modèle dbt : mêmes colonnes, mêmes types, mêmes règles. Sans connexion à Snowflake (ADR 006)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "tic_moves-v1.odcs.yaml"
MODELS = ROOT / "dbt" / "models" / "silver" / "_silver__models.yml"
MODEL = "silver_tic_moves"
VERSION = 1

# Colonnes de la table absentes du contrat (ADR 006). Toute autre différence est une erreur.
INTERNAL_COLUMNS = {"source_file", "loaded_at"}


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def table() -> dict:
    (schema,) = load(CONTRACT)["schema"]
    return schema


@pytest.fixture(scope="module")
def properties(table) -> dict[str, dict]:
    return {p["name"]: p for p in table["properties"]}


@pytest.fixture(scope="module")
def model() -> dict:
    return next(m for m in load(MODELS)["models"] if m["name"] == MODEL)


@pytest.fixture(scope="module")
def published(model) -> dict[str, dict]:
    return {c["name"]: c for c in model["columns"] if c["name"] not in INTERNAL_COLUMNS}


def accepted_values(column: dict) -> list[str] | None:
    for test in column.get("data_tests", []):
        if isinstance(test, dict) and "accepted_values" in test:
            return test["accepted_values"]["arguments"]["values"]
    return None


def test_model_is_versioned_and_enforced(model, table):
    assert model["config"]["contract"]["enforced"] is True
    assert [v["v"] for v in model["versions"]] == [VERSION]
    assert table["physicalName"] == f"{MODEL}_v{VERSION}".upper()
    assert load(CONTRACT)["version"].split(".")[0] == str(VERSION)


def test_internal_columns_exist_in_the_model(model):
    assert INTERNAL_COLUMNS <= {c["name"] for c in model["columns"]}


def test_columns_are_the_same_in_the_same_order(properties, published):
    assert list(properties) == list(published)


def test_physical_names_are_uppercase(properties):
    assert all(p["physicalName"] == name.upper() for name, p in properties.items())


def test_types_are_the_same(properties, published):
    assert {n: p["physicalType"].lower() for n, p in properties.items()} == {
        n: c["data_type"].lower() for n, c in published.items()
    }


def test_required_columns_are_tested_by_dbt(properties, published):
    required = {n for n, p in properties.items() if p["required"]}
    assert required == {n for n, c in published.items() if "not_null" in c.get("data_tests", [])}


def test_allowed_values_are_the_same(properties, published):
    # source_system et terminal_id : dbt n'a pas de liste, le contrat nomme les terminaux livrés.
    in_contract = {n: [e["value"] for e in p["enum"]] for n, p in properties.items() if "enum" in p}
    for name in ("source_system", "terminal_id"):
        assert in_contract.pop(name)
    in_dbt = {n: accepted_values(c) for n, c in published.items() if accepted_values(c)}
    assert in_contract == in_dbt
