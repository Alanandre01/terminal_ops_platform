"""Détecteurs et règles de contrôle du profilage, sur quelques lignes écrites à la main (sans générer les 61 jours)."""

from __future__ import annotations

import json

import pandas as pd
import pytest

import anomaly_detectors as D
from deposit_reader import DepositFile


def frame(rows: list[dict], file: str = "T1_moves_20261025_v01.csv", day: str = "2026-10-25", version: int = 1) -> pd.DataFrame:
    out = pd.DataFrame(rows, dtype="object")
    out["_day"], out["_file"], out["_version"] = day, file, version
    return out


# ---------------------------------------------------------------- règles de contrôle

@pytest.mark.parametrize("number, expected", [
    ("CSQU3054383", True),  # exemple de la norme ISO 6346
    ("CSQU3054384", False),  # chiffre de contrôle faux
    ("ostu 305438 3".replace("ostu", "csqu"), True),  # forme Gamma : minuscules et espaces
    ("CSQU 305438-3", True),  # forme Beta
    ("CSQU305438", False),  # trop court
    ("1234U3054383", False),  # le propriétaire doit être en lettres
])
def test_iso6346(number, expected):
    assert D.is_valid_container(number) is expected


def test_iso6346_remainder_ten_means_zero():
    # Un reste de 10 donne le chiffre de contrôle 0. On cherche un numéro de série qui produit ce reste.
    serial = next(f"ABCD{n:06d}" for n in range(1000) if sum(
        (D._LETTER_VALUES[c] if c.isalpha() else int(c)) * 2 ** i for i, c in enumerate(f"ABCD{n:06d}")) % 11 == 10)
    assert D.is_valid_container(serial + "0") is True
    assert D.is_valid_container(serial + "1") is False


@pytest.mark.parametrize("imo, expected", [("9074729", True), ("9074728", False), ("907472", False), ("90747AB", False)])
def test_imo(imo, expected):
    assert D.is_valid_imo(imo) is expected


def test_normalize_container():
    assert {D.normalize_container(v) for v in ("OSTU1234563", "OSTU 123456-3", "ostu 123456 3", "ostu1234563")} == {"OSTU1234563"}


# ---------------------------------------------------------------- détecteurs

def alpha_moves(rows):
    base = {"move_id": "1", "container_no": "CSQU3054383", "start_time": "2026-10-25 10:00:00",
            "end_time": "2026-10-25 10:01:00", "corrected_from_id": None}
    return {("T1", "moves"): frame([{**base, **r} for r in rows])}


def test_bad_check_digit_marks_the_line_not_its_twins():
    data = alpha_moves([{"move_id": "1"}, {"move_id": "2", "container_no": "CSQU3054384"}])
    found = D.detect_bad_check_digit(data, {"T1": "alpha"})
    assert found["record_id"].tolist() == ["2"] and found["anomaly_type"].iloc[0] == "bad_check_digit"


def test_duplicate_lines_ignore_first_occurrence_and_other_files():
    rows = [{"move_id": "1"}, {"move_id": "1"}, {"move_id": "2"}]
    found = D.detect_duplicate_lines(alpha_moves(rows), {"T1": "alpha"})
    assert found["record_id"].tolist() == ["1"]


def test_alpha_correction_points_to_the_corrected_line():
    data = alpha_moves([{"move_id": "1"}, {"move_id": "9", "corrected_from_id": "1"}])
    assert D.detect_alpha_corrections(data)["record_id"].tolist() == ["1"]
    assert D.corrected_ids(data) == {"T1": {"1"}}


def test_ambiguous_hour_needs_end_before_start_in_the_changeover_hour():
    data = alpha_moves([
        {"move_id": "1", "start_time": "2026-10-25 02:53:01", "end_time": "2026-10-25 02:02:37"},  # à cheval
        {"move_id": "2", "start_time": "2026-10-25 02:02:11", "end_time": "2026-10-25 02:16:45"},  # texte normal
        {"move_id": "3", "start_time": "2026-10-25 10:30:00", "end_time": "2026-10-25 10:05:00"},  # hors tranche
    ])
    assert D.detect_ambiguous_hour(data)["record_id"].tolist() == ["1"]
    assert len(D.changeover_moves(data[("T1", "moves")])) == 2


def test_quay_move_is_defined_by_the_vessel_not_by_the_code():
    rows = [
        {"NUM_MVT": "1", "ORIGINE": "NAVIRE", "DESTINATION": "PARC", "NUM_ESCALE": None},  # déchargement sans escale
        {"NUM_MVT": "2", "ORIGINE": "PARC", "DESTINATION": "NAVIRE", "NUM_ESCALE": None},  # restow, code 60
        {"NUM_MVT": "3", "ORIGINE": "PARC", "DESTINATION": "PORTE", "NUM_ESCALE": None},  # pas un mouvement de quai
        {"NUM_MVT": "4", "ORIGINE": "NAVIRE", "DESTINATION": "PARC", "NUM_ESCALE": "ESC2026/0001"},
    ]
    found = D.detect_quay_without_call({("T4", "moves"): frame(rows, "T4_moves_20261001_v01.csv", "2026-10-01")})
    assert found["record_id"].tolist() == ["1", "2"]


def test_rectifications_compare_successive_versions():
    cols = {"NUM_MVT": ["1", "2", "3"], "ENGIN": ["A", "B", "C"]}
    v1 = frame(pd.DataFrame(cols).to_dict("records"), "T4_moves_20261008_v01.csv", "2026-10-08", 1)
    v2 = frame([{"NUM_MVT": "1", "ENGIN": "A"}, {"NUM_MVT": "2", "ENGIN": "Z"}, {"NUM_MVT": "4", "ENGIN": "D"}],
               "T4_moves_20261008_v02.csv", "2026-10-08", 2)
    found = D.detect_rectifications({("T4", "moves"): pd.concat([v1, v2], ignore_index=True)})
    by_type = found.groupby("anomaly_type")["record_id"].apply(list).to_dict()
    assert by_type == {"rectification_added": ["4"], "rectification_modified": ["2"], "rectification_removed": ["3"]}
    assert found["file_name"].eq("T4_moves_20261008_v01.csv").all()  # la vérité nomme la v01


def test_beta_versions_flag_version_two_and_above():
    rows = [{"event_id": "1", "version": "1"}, {"event_id": "1", "version": "2"}]
    found = D.detect_beta_versions({("T3", "moves"): frame(rows, "T3_moves_20261001_v01.jsonl", "2026-10-01")})
    assert found["record_id"].tolist() == ["1"]


# ---------------------------------------------------------------- dépôts, sur de vrais petits fichiers

def write_deposit(tmp_path, day, deposited_at_utc, sha_ok=True, version=1):
    folder = tmp_path / "tos=alpha" / "terminal=T1" / f"date={day}"
    folder.mkdir(parents=True, exist_ok=True)
    compact = day.replace("-", "")
    data = folder / f"T1_yard_check_{compact}_v{version:02d}.csv"
    data.write_text("check_date,container_count,teu_count\n" + f"{day},10,15.00\n", encoding="utf-8")
    import hashlib
    digest = hashlib.sha256(data.read_bytes()).hexdigest() if sha_ok else "0" * 64
    manifest = folder / f"T1_manifest_{compact}_v{version:02d}.json"
    manifest.write_text(json.dumps({"deposited_at_utc": deposited_at_utc,
                                    "files": [{"name": data.name, "sha256": digest}]}), encoding="utf-8")
    return [DepositFile(data, "alpha", "T1", "yard_check", day, version),
            DepositFile(manifest, "alpha", "T1", "manifest", day, version)]


def test_deposit_anomalies(tmp_path):
    files = (
        write_deposit(tmp_path, "2026-10-01", "2026-10-02T00:30:00Z")  # 2 h 30 Paris : à l'heure
        + write_deposit(tmp_path, "2026-10-02", "2026-10-03T03:10:00Z")  # 5 h 10 Paris : après 4 h
        + write_deposit(tmp_path, "2026-10-03", "2026-10-06T08:00:00Z")  # J+3 : journée en retard
        + write_deposit(tmp_path, "2026-10-04", "2026-10-05T00:30:00Z", sha_ok=False)  # somme fausse
    )
    found = D.detect_deposit_anomalies(files)
    assert dict(zip(found["business_date"], found["anomaly_type"])) == {
        "2026-10-02": "late_deposit", "2026-10-03": "late_day", "2026-10-04": "refused_deposit"}
    assert found["record_id"].eq("").all()


def test_schema_drift_detects_a_column_added_at_the_end(tmp_path):
    def csv_file(day, header):
        folder = tmp_path / f"date={day}"
        folder.mkdir()
        path = folder / f"T1_moves_{day.replace('-', '')}_v01.csv"
        path.write_text(header + "\n", encoding="utf-8")
        return DepositFile(path, "alpha", "T1", "moves", day, 1)
    files = [csv_file("2026-10-01", "a,b"), csv_file("2026-10-02", "a,b"), csv_file("2026-10-03", "a,b,seal_number"),
             csv_file("2026-10-04", "b,a")]
    found = D.detect_schema_drift(files)
    assert dict(zip(found["business_date"], found["anomaly_type"])) == {
        "2026-10-03": "added_column", "2026-10-04": "schema_change"}
