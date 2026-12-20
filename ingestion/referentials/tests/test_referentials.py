"""Seeds de référentiels : mêmes contrôles que les tests dbt, plus la règle de construction du seed UN/LOCODE.

Les tests dbt (`unique`, `not_null`, `accepted_values`) tournent sur Snowflake ; ceux-ci les doublent en local, sans connexion.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

import build_ref_unlocode as B

SEEDS = Path(__file__).resolve().parents[3] / "dbt" / "seeds"


def read_seed(name: str) -> list[dict[str, str]]:
    with (SEEDS / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def source_row(country="FR", location="LEH", function="12345---", name="Le Havre"):
    return {"Change": "", "Country": country, "Location": location, "Name": name, "NameWoDiacritics": name,
            "Subdivision": "76", "Status": "AF", "Function": function, "Date": "1901", "IATA": "", "Coordinates": "",
            "Remarks": ""}


def test_seed_rows_keep_only_the_four_ports_sorted_by_code():
    rows = B.seed_rows([
        source_row("FR", "ZZZ"), source_row("BE", "ANR", "12345---"),  # hors périmètre
        source_row("FR", "MTX", "123-----"), source_row("FR", "LEH"),
        source_row("FR", "DKK", "12--5---"), source_row("FR", "FOS", "123---7-"),
    ])
    assert [r["locode"] for r in rows] == ["FRDKK", "FRFOS", "FRLEH", "FRMTX"]


def test_seed_rows_fail_when_a_port_is_missing_or_not_a_sea_port():
    four = [source_row("FR", code) for code in ("LEH", "FOS", "DKK", "MTX")]
    with pytest.raises(ValueError, match="absents"):
        B.seed_rows(four[:3])
    with pytest.raises(ValueError, match="fonction"):
        B.seed_rows(four[:3] + [source_row("FR", "MTX", "--3-----")])


def test_unlocode_seed_contains_the_four_ports_of_the_project():
    by_code = {r["locode"]: r for r in read_seed("ref_unlocode.csv")}
    for locode in ("FRLEH", "FRFOS", "FRDKK", "FRMTX"):
        assert by_code[locode]["function"].startswith("1"), locode
    assert by_code["FRMTX"]["name"] == "Montoir-de-Bretagne"


def test_unlocode_seed_keys_and_leading_zeros():
    rows = read_seed("ref_unlocode.csv")
    codes = [r["locode"] for r in rows]
    assert codes == ["FRDKK", "FRFOS", "FRLEH", "FRMTX"]
    assert all(r["locode"] == r["country_code"] + r["location_code"] for r in rows)
    assert all(r["country_code"] == "FR" and r["function"].startswith("1") for r in rows)
    assert {r["last_update_yymm"] for r in rows if r["locode"] == "FRMTX"} == {"0212"}  # le zéro de tête survit


def test_size_type_seed_gives_length_and_teu():
    rows = {r["iso_type_code"]: r for r in read_seed("ref_iso_size_type.csv")}
    assert set(rows) == {"22G1", "22R1", "42G1", "45G1", "45R1", "L5G1"}
    teu_of_length = {"20": "1", "40": "2", "45": "2.25"}
    for code, row in rows.items():
        assert row["teu"] == teu_of_length[row["length_ft"]], code
        assert row["type_group_code"] == code[2:]
    assert (rows["45G1"]["length_ft"], rows["L5G1"]["length_ft"]) == ("40", "45")


def test_size_type_seed_covers_the_generator_codes():
    config = pytest.importorskip("config")
    seed = {r["iso_type_code"]: r for r in read_seed("ref_iso_size_type.csv")}
    assert {code for code, _, _ in config.ISO_TYPES} == set(seed)
    for code, teu, _ in config.ISO_TYPES:
        assert float(seed[code]["teu"]) == teu
