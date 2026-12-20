"""Détecteurs d'anomalies : ils lisent seulement `landing/`, jamais la vérité terrain.

Chaque détecteur renvoie un tableau (anomaly_type, terminal, business_date, file_name, record_id),
les mêmes colonnes que `_truth/anomalies.csv`, pour que le rapprochement soit une simple jointure.
Un identifiant vide désigne une anomalie qui porte sur un fichier ou un dépôt entier.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from deposit_reader import DepositFile, header_of, read_manifest

COLUMNS = ["anomaly_type", "terminal", "business_date", "file_name", "record_id"]
PARIS = ZoneInfo("Europe/Paris")
UTC = ZoneInfo("UTC")

# Colonnes utilisées par les détecteurs, par TOS (noms lus dans les fichiers, SPEC.md section 5).
MOVES = {
    "alpha": {"id": "move_id", "container": "container_no"},
    "beta": {"id": "event_id", "container": "container_number"},
    "gamma": {"id": "NUM_MVT", "container": "NUM_CONTENEUR"},
}
STOCK_CONTAINER = {"alpha": "container_no", "beta": "container_number", "gamma": "NUM_CONTENEUR"}
DOWNTIME_ID = {"alpha": "downtime_id", "beta": "downtime_id", "gamma": "NUM_ARRET"}
CALL_ID = {"alpha": "call_no", "beta": "visit_id", "gamma": "NUM_ESCALE"}
CALL_IMO = {"alpha": "vessel_imo", "beta": "vessel_imo", "gamma": "IMO"}

ALPHA_CHANGEOVER = "2026-10-25 02:"  # tranche répétée par le changement d'heure (ADR 002)


def empty() -> pd.DataFrame:
    return pd.DataFrame(columns=COLUMNS)


def _result(anomaly_type: str, frame: pd.DataFrame) -> pd.DataFrame:
    """Met un tableau (terminal, day, file, record) au format commun, sans doublon."""
    if frame.empty:
        return empty()
    out = pd.DataFrame({
        "anomaly_type": anomaly_type,
        "terminal": frame["terminal"],
        "business_date": frame["day"],
        "file_name": frame["file"],
        "record_id": frame["record"].fillna("").astype(str),
    })
    return out[COLUMNS].drop_duplicates().reset_index(drop=True)


def _lines(terminal: str, rows: pd.DataFrame, record: pd.Series) -> pd.DataFrame:
    return pd.DataFrame({"terminal": terminal, "day": rows["_day"], "file": rows["_file"], "record": record})


def _concat(frames: list[pd.DataFrame]) -> pd.DataFrame:
    frames = [f for f in frames if not f.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


# ---------------------------------------------------------------- chiffres de contrôle ISO 6346 et IMO

_LETTER_VALUES: dict[str, int] = {}
_value = 10
for _letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    if _value % 11 == 0:  # la norme saute les multiples de 11
        _value += 1
    _LETTER_VALUES[_letter] = _value
    _value += 1


def normalize_container(raw: str) -> str:
    """`ostu 123456 3`, `OSTU 123456-3` et `OSTU1234563` donnent tous `OSTU1234563`."""
    return "".join(ch for ch in str(raw).upper() if ch.isalnum())


def is_valid_container(raw: str) -> bool:
    """ISO 6346 : 4 lettres, 6 chiffres, chiffre de contrôle = somme pondérée modulo 11 (10 devient 0)."""
    number = normalize_container(raw)
    if len(number) != 11 or not number[:4].isalpha() or not number[4:].isdigit():
        return False
    total = sum((_LETTER_VALUES[c] if c.isalpha() else int(c)) * 2 ** i for i, c in enumerate(number[:10]))
    return total % 11 % 10 == int(number[10])


def is_valid_imo(raw: str) -> bool:
    """IMO : 7 chiffres, le dernier est la somme des six premiers pondérés 7 à 2, modulo 10."""
    text = str(raw)
    if len(text) != 7 or not text.isdigit():
        return False
    return sum(int(d) * (7 - i) for i, d in enumerate(text[:6])) % 10 == int(text[6])


def _invalid_values(series: pd.Series, validator) -> pd.Series:
    """Masque des valeurs présentes et invalides ; le contrôle ne se fait qu'une fois par valeur distincte."""
    verdict = {value: validator(value) for value in series.dropna().unique()}
    return series.map(verdict).eq(False)


def detect_bad_check_digit(data: dict, tos_of: dict[str, str]) -> pd.DataFrame:
    """Numéro de conteneur au chiffre de contrôle faux, dans les mouvements et dans le stock initial."""
    parts = []
    for (terminal, feed), frame in data.items():
        if feed not in ("moves", "initial_stock") or frame.empty:
            continue
        tos = tos_of[terminal]
        column = MOVES[tos]["container"] if feed == "moves" else STOCK_CONTAINER[tos]
        bad = frame[_invalid_values(frame[column], is_valid_container)]
        # Mouvement : l'identifiant du mouvement. Stock : le numéro, qui n'a pas d'autre identifiant.
        record = bad[MOVES[tos]["id"]] if feed == "moves" else bad[column].map(normalize_container)
        parts.append(_lines(terminal, bad, record))
    return _result("bad_check_digit", _concat(parts))


# ---------------------------------------------------------------- lignes répétées, versions, corrections

def detect_duplicate_lines(data: dict, tos_of: dict[str, str]) -> pd.DataFrame:
    """Lignes identiques sur toutes les colonnes source, dans un même fichier (hors première occurrence)."""
    parts = []
    for (terminal, feed), frame in data.items():
        if frame.empty:
            continue
        source = [c for c in frame.columns if not c.startswith("_")]
        repeated = frame[frame.duplicated(subset=["_file"] + source, keep="first")]
        id_col = MOVES[tos_of[terminal]]["id"] if feed == "moves" else source[0]
        parts.append(_lines(terminal, repeated, repeated[id_col]))
    return _result("duplicate_line", _concat(parts))


def detect_beta_versions(data: dict) -> pd.DataFrame:
    """Lignes Beta en `version` 2 ou plus (mouvements et escales)."""
    parts = []
    for (terminal, feed), frame in data.items():
        if terminal != "T3" or feed not in ("moves", "vessel_calls") or frame.empty:
            continue
        later = frame[frame["version"].astype(int) >= 2]
        parts.append(_lines(terminal, later, later["event_id" if feed == "moves" else "visit_id"]))
    return _result("beta_version", _concat(parts))


def detect_alpha_corrections(data: dict) -> pd.DataFrame:
    """Lignes Alpha qui en corrigent une autre : l'identifiant est celui de la ligne désignée."""
    parts = []
    for (terminal, feed), frame in data.items():
        if feed != "moves" or "corrected_from_id" not in frame:
            continue
        corrections = frame[frame["corrected_from_id"].notna()]
        parts.append(_lines(terminal, corrections, corrections["corrected_from_id"]))
    return _result("alpha_correction", _concat(parts))


def corrected_ids(data: dict) -> dict[str, set[str]]:
    """Par terminal Alpha, identifiants des mouvements corrigés ensuite par une autre ligne."""
    return {terminal: set(frame["corrected_from_id"].dropna())
            for (terminal, feed), frame in data.items()
            if feed == "moves" and "corrected_from_id" in frame}


# ---------------------------------------------------------------- heure ambiguë (Alpha)

def changeover_moves(frame: pd.DataFrame) -> pd.DataFrame:
    """Mouvements Alpha du 25 octobre dont le début ou la fin tombe dans la tranche 2 h - 3 h."""
    touches = frame["start_time"].str.startswith(ALPHA_CHANGEOVER, na=False) | \
        frame["end_time"].str.startswith(ALPHA_CHANGEOVER, na=False)
    return frame[touches & (frame["_day"] == "2026-10-25")]


def written_backwards(frame: pd.DataFrame) -> pd.Series:
    """Fin écrite avant le début. Alpha écrit `AAAA-MM-JJ HH:MM:SS` : l'ordre du texte est l'ordre du temps."""
    return frame["end_time"].notna() & (frame["end_time"] < frame["start_time"])


def detect_ambiguous_hour(data: dict) -> pd.DataFrame:
    """Mouvements Alpha de la tranche 2 h - 3 h du 25 octobre dont la fin est écrite avant le début."""
    parts = []
    for (terminal, feed), frame in data.items():
        if feed != "moves" or "start_time" not in frame:
            continue
        window = changeover_moves(frame)
        window = window[written_backwards(window)]
        parts.append(_lines(terminal, window, window["move_id"]))
    return _result("ambiguous_hour", _concat(parts))


# ---------------------------------------------------------------- Gamma : sans escale, rectificatifs

def detect_quay_without_call(data: dict) -> pd.DataFrame:
    """Mouvements Gamma de quai (le navire est l'origine ou la destination) sans numéro d'escale."""
    frame = data[("T4", "moves")]
    on_vessel = (frame["ORIGINE"] == "NAVIRE") | (frame["DESTINATION"] == "NAVIRE")
    quay = frame[on_vessel & frame["NUM_ESCALE"].isna()]
    return _result("quay_move_without_call", _lines("T4", quay, quay["NUM_MVT"]))


def detect_rectifications(data: dict) -> pd.DataFrame:
    """Compare deux versions successives d'une même journée Gamma : lignes ajoutées, retirées, modifiées."""
    out = []
    for (terminal, feed), frame in data.items():
        if terminal != "T4" or feed not in ("moves", "downtimes") or frame.empty:
            continue
        key = "NUM_MVT" if feed == "moves" else "NUM_ARRET"
        others = [c for c in frame.columns if not c.startswith("_") and c != key]
        for day, group in frame.groupby("_day"):
            versions = sorted(group["_version"].unique())
            for older, newer in zip(versions, versions[1:]):
                old, new = group[group["_version"] == older], group[group["_version"] == newer]
                merged = old[[key] + others].merge(new[[key] + others], on=key, how="outer",
                                                   suffixes=("_old", "_new"), indicator=True)
                both = merged[merged["_merge"] == "both"]
                differs = pd.Series(False, index=both.index)
                for column in others:
                    before, after = both[f"{column}_old"], both[f"{column}_new"]
                    differs |= ~((before == after) | (before.isna() & after.isna()))
                found = {"rectification_added": merged.loc[merged["_merge"] == "right_only", key],
                         "rectification_removed": merged.loc[merged["_merge"] == "left_only", key],
                         "rectification_modified": both.loc[differs, key]}
                for kind, ids in found.items():
                    out.append(pd.DataFrame({"terminal": terminal, "day": day, "file": old["_file"].iloc[0],
                                             "record": ids.to_numpy(), "anomaly_type": kind}))
    result = _concat(out)
    if result.empty:
        return empty()
    return _concat([_result(kind, group) for kind, group in result.groupby("anomaly_type")])


# ---------------------------------------------------------------- dépôts : manifestes et en-têtes

def to_paris(utc_text: str) -> datetime:
    return datetime.strptime(utc_text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC).astimezone(PARIS)


def deadline_of(day: str) -> datetime:
    """Heure limite d'une journée : J+1 à 4 h, heure de Paris (accord d'interface, section 7)."""
    return datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=PARIS) + timedelta(days=1, hours=4)


def detect_deposit_anomalies(files: list[DepositFile]) -> pd.DataFrame:
    """Somme SHA-256 fausse, `v01` déposée après 4 h à J+1, journée livrée à J+2 ou plus tard."""
    rows = []
    for f in files:
        if f.feed != "manifest":
            continue
        manifest = read_manifest(f)
        if any(hashlib.sha256((f.path.parent / e["name"]).read_bytes()).hexdigest() != e["sha256"]
               for e in manifest["files"]):
            rows.append(("refused_deposit", f.terminal, f.day, f.name, ""))
        if f.version == 1:  # un rectificatif n'est pas un dépôt en retard
            deposited = to_paris(manifest["deposited_at_utc"])
            if deposited >= deadline_of(f.day) + timedelta(hours=20):  # J+2 à 0 h
                rows.append(("late_day", f.terminal, f.day, f.name, ""))
            elif deposited > deadline_of(f.day):
                rows.append(("late_deposit", f.terminal, f.day, f.name, ""))
    return pd.DataFrame(rows, columns=COLUMNS)


def detect_schema_drift(files: list[DepositFile]) -> pd.DataFrame:
    """Colonne ajoutée en fin de ligne : l'en-tête diffère de celui du premier fichier du flux."""
    rows, reference = [], {}
    for f in files:
        if f.feed == "manifest":
            continue
        header = header_of(f)
        base = reference.setdefault((f.terminal, f.feed), header)
        if header != base:
            appended = header[:len(base)] == base
            rows.append(("added_column" if appended else "schema_change", f.terminal, f.day, f.name, ""))
    return pd.DataFrame(rows, columns=COLUMNS)


def run_all(files: list[DepositFile], data: dict, tos_of: dict[str, str]) -> pd.DataFrame:
    parts = [
        detect_bad_check_digit(data, tos_of), detect_duplicate_lines(data, tos_of),
        detect_beta_versions(data), detect_alpha_corrections(data), detect_ambiguous_hour(data),
        detect_quay_without_call(data), detect_rectifications(data),
        detect_deposit_anomalies(files), detect_schema_drift(files),
    ]
    return _concat(parts)
