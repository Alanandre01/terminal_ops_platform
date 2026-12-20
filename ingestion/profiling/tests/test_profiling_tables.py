"""Formes, colonnes, clés et rapprochement du profilage, sur de petits tableaux écrits à la main."""

from __future__ import annotations

import pandas as pd

import profiling_tables as T
from formatting import fmt_int, fmt_pct, md_table
from reconciliation import file_key, reconcile


def text_frame(**columns) -> pd.DataFrame:
    frame = pd.DataFrame(columns, dtype="object")
    frame["_terminal"], frame["_day"], frame["_version"] = "T1", "2026-10-01", 1
    frame["_file"] = "T1_moves_20261001_v01.csv"
    frame["_line"] = range(1, len(frame) + 1)
    return frame


def test_mask_replaces_digits_and_letters_only():
    values = pd.Series(["OSTU1234563", "ostu 123456 3", "OSTU 123456-3", "TERMINÉ"], dtype="object")
    assert T.mask_of(values).tolist() == ["AAAA9999999", "aaaa 999999 9", "AAAA 999999-9", "AAAAAAA"]


def test_mask_counts_sorted_by_count_then_mask():
    counts = T.mask_counts(pd.Series(["a1", "b2", "c3", "dd", None], dtype="object"))
    assert counts.to_dict() == {"a9": 3, "aa": 1} and list(counts.index) == ["a9", "aa"]


def test_profile_columns_lists_codes_and_counts_missing():
    frame = text_frame(code=["LD", "LD", "DS", None], weight=["100", "200", "300", "400"])
    profile = T.profile_columns(frame).set_index("column")
    assert profile.loc["code", "missing"] == 1 and profile.loc["code", "distinct"] == 2
    assert profile.loc["code", "detail"] == "`LD` (2), `DS` (1)"
    assert profile.loc["weight", "kind"] == "valeurs"


def test_profile_columns_ignores_files_without_the_column():
    frame = pd.concat([text_frame(a=["1", "2"], seal=[None, None]).assign(_file="old.csv"),
                       text_frame(a=["3", "4"], seal=["X1", None]).assign(_file="new.csv")], ignore_index=True)
    headers = {"old.csv": ["a"], "new.csv": ["a", "seal"]}
    profile = T.profile_columns(frame, headers).set_index("column")
    assert profile.loc["seal", "missing"] == 1  # une ligne sur les deux de new.csv, old.csv ne compte pas
    assert "présente dans 1 fichiers sur 2" in profile.loc["seal", "detail"]


def test_profile_dates_reads_formats_and_bounds():
    frame = text_frame(local=["2026-10-25 02:30:00", "2026-10-01 10:00:00"],
                       epoch=["1790816615000", "1790816719000"], fr=["01/10/2026", "30/11/2026"],
                       text=["abc", "def"])
    dates = T.profile_dates(frame).set_index("column")
    assert set(dates.index) == {"local", "epoch", "fr"}
    assert dates.loc["local", "min"] == "2026-10-01 10:00:00"
    assert dates.loc["epoch", "format"] == "epoch en millisecondes" and dates.loc["epoch", "min"].endswith("Z")
    assert (dates.loc["fr", "min"], dates.loc["fr", "max"]) == ("01/10/2026", "30/11/2026")


def test_key_stats_counts_repeats_in_file_across_days_and_versions():
    frame = pd.concat([
        text_frame(id=["1", "1", "2"]),  # "1" répété dans le même fichier
        text_frame(id=["2"]).assign(_day="2026-10-02", _file="T1_moves_20261002_v01.csv"),  # "2" revient le lendemain
        text_frame(id=["3"]).assign(_version=2, _file="T1_moves_20261001_v02.csv"),  # "3" seul, autre version
    ], ignore_index=True)
    stats = T.key_stats(frame, ["id"])
    assert (stats["rows"], stats["distinct"], stats["repeated_in_file"], stats["in_several_days"]) == (5, 3, 1, 1)


def test_latest_version_keeps_the_highest_version_per_day():
    frame = pd.concat([text_frame(id=["1", "2"]), text_frame(id=["1"]).assign(_version=2)], ignore_index=True)
    assert T.latest_version_rows(frame)["_version"].tolist() == [2]


def test_formatting_uses_plain_ascii_spaces():
    assert fmt_int(1234567) == "1 234 567" and "\u00a0" not in fmt_int(1234567)
    assert [fmt_pct(1, 3), fmt_pct(0, 5), fmt_pct(1, 5000), fmt_pct(5, 5)] == ["33,3 %", "0 %", "< 0,1 %", "100 %"]
    assert md_table(["a"], [["x|y"]]).endswith("| x\\|y |")


# ---------------------------------------------------------------- rapprochement

def truth_row(kind, file, record, terminal="T1"):
    return {"anomaly_type": kind, "terminal": terminal, "business_date": "2026-10-01", "file_name": file,
            "record_id": record, "detail": "d"}


def found_row(kind, file, record, terminal="T1"):
    return {k: v for k, v in truth_row(kind, file, record, terminal).items() if k != "detail"}


def test_file_key_drops_the_version_suffix():
    assert file_key("T4_moves_20261008_v02.csv") == file_key("T4_moves_20261008_v01.csv") == "T4_moves_20261008.csv"


def test_reconcile_classifies_found_missing_and_extra_lines():
    truth = pd.DataFrame([
        truth_row("bad_check_digit", "T1_moves_20261001_v01.csv", "1"),  # retrouvée
        truth_row("bad_check_digit", "T1_moves_20261001_v01.csv", "2"),  # non retrouvée
        truth_row("quay_move_without_call", "T4_moves_20261001_v01.csv", "9", "T4"),
    ])
    found = pd.DataFrame([
        found_row("bad_check_digit", "T1_moves_20261001_v02.csv", "1"),  # jumeau v02 : compte comme la v01
        found_row("bad_check_digit", "T1_moves_20261002_v01.csv", "4"),  # mouvement ensuite corrigé
        found_row("bad_check_digit", "T1_moves_20261002_v01.csv", "5"),  # inexpliquée
        found_row("quay_move_without_call", "T4_moves_20261001_v01.csv", "9", "T4"),  # retrouvée
        found_row("quay_move_without_call", "T4_moves_20261003_v01.csv", "9", "T4"),  # autre apparition de 9
    ])
    result = reconcile(found, truth, {"T1": {"4"}})
    bad = result.summary.set_index(["anomaly_type", "terminal"]).loc[("bad_check_digit", "T1")]
    assert (bad["expected"], bad["found"], bad["missing"], bad["corrected_move"], bad["unexplained"]) == (2, 1, 1, 1, 1)
    quay = result.summary.set_index(["anomaly_type", "terminal"]).loc[("quay_move_without_call", "T4")]
    assert (quay["found"], quay["other_appearance"]) == (1, 1)
    assert result.missing["record_id"].tolist() == ["2"] and result.unexplained["record_id"].tolist() == ["5"]
