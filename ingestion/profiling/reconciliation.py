"""Rapprochement des anomalies trouvées dans `landing/` et de la vérité terrain du générateur.

Une ligne est identifiée par (type, terminal, fichier sans son suffixe de version, identifiant) :
un jumeau `v01` / `v02` du même contenu compte une fois. Les lignes trouvées en plus sont classées ;
les lignes attendues et non trouvées restent à expliquer une à une (`docs/profiling/lecture.md`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

KEY = ["anomaly_type", "terminal", "file_key", "record_id"]
VERSION_SUFFIX = re.compile(r"_v\d{2}(?=\.)")


def file_key(name: str) -> str:
    """`T4_moves_20261008_v02.csv` donne `T4_moves_20261008.csv`."""
    return VERSION_SUFFIX.sub("", name)


def read_truth(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False)


@dataclass
class Reconciliation:
    summary: pd.DataFrame  # une ligne par (type, terminal)
    missing: pd.DataFrame  # lignes attendues et non trouvées, avec le détail de la vérité
    unexplained: pd.DataFrame  # lignes trouvées en plus, sans explication par les données
    truth_rows: dict  # (type, terminal) -> lignes de la vérité, avant dédoublonnage


def reconcile(found: pd.DataFrame, truth: pd.DataFrame, corrected: dict[str, set[str]]) -> Reconciliation:
    """`corrected` : par terminal Alpha, les mouvements corrigés ensuite par une autre ligne."""
    truth = truth.assign(file_key=truth["file_name"].map(file_key))
    found = found.assign(file_key=found["file_name"].map(file_key))
    truth_rows = truth.groupby(["anomaly_type", "terminal"]).size().to_dict()

    expected = truth.drop_duplicates(KEY)
    seen = found.drop_duplicates(KEY)
    merged = expected.merge(seen[KEY], on=KEY, how="outer", indicator=True)
    # Pour les lignes trouvées en plus : l'enregistrement est-il attendu ailleurs ?
    truth_records = set(zip(expected["anomaly_type"], expected["terminal"], expected["record_id"]))

    def classify(row) -> str:
        if row["_merge"] == "both":
            return "found"
        if row["_merge"] == "left_only":
            return "missing"
        if row["record_id"] and (row["anomaly_type"], row["terminal"], row["record_id"]) in truth_records:
            return "other_appearance"
        if row["anomaly_type"] == "bad_check_digit" and row["record_id"] in corrected.get(row["terminal"], set()):
            return "corrected_move"
        return "unexplained"

    merged["status"] = merged.apply(classify, axis=1)
    table = merged.groupby(["anomaly_type", "terminal", "status"]).size().unstack(fill_value=0)
    for column in ("found", "missing", "other_appearance", "corrected_move", "unexplained"):
        if column not in table:
            table[column] = 0
    summary = table.reset_index()
    summary["expected"] = summary["found"] + summary["missing"]
    summary["truth_rows"] = [truth_rows.get((t, term), 0) for t, term in zip(summary["anomaly_type"], summary["terminal"])]
    summary = summary[["anomaly_type", "terminal", "truth_rows", "expected", "found", "missing",
                       "other_appearance", "corrected_move", "unexplained"]].sort_values(["anomaly_type", "terminal"])
    missing = merged[merged["status"] == "missing"].drop(columns=["_merge", "status"]).sort_values(KEY)
    unexplained = merged[merged["status"] == "unexplained"][KEY].sort_values(KEY)
    return Reconciliation(summary.reset_index(drop=True), missing.reset_index(drop=True),
                          unexplained.reset_index(drop=True), truth_rows)
