"""Chiffres des fiches : volumes, dépôts, colonnes, clés candidates, formats de date, contrôles.

Tout travaille sur des tableaux de texte (voir `deposit_reader`). Les fonctions renvoient des
tableaux ou des dictionnaires ; la mise en page est dans `markdown_report`.
"""

from __future__ import annotations

import hashlib
from datetime import date, timedelta

import pandas as pd

from anomaly_detectors import STOCK_CONTAINER, is_valid_container, is_valid_imo, normalize_container, to_paris
from deposit_reader import DepositFile, read_manifest, source_columns
from formatting import fmt_int, fmt_number, fmt_pct

MAX_CODES = 25  # au-delà, une colonne est décrite par ses formes plutôt que par ses valeurs

# Masque dominant d'une colonne de date ou d'heure -> libellé du format.
TEMPORAL = {
    "9999-99-99 99:99:99": "AAAA-MM-JJ HH:MM:SS, heure locale sans offset",
    "9999-99-99A99:99:99A": "ISO 8601 UTC, suffixe Z",
    "9999999999999": "epoch en millisecondes",
    "9999-99-99": "AAAA-MM-JJ",
    "99/99/9999": "JJ/MM/AAAA",
}

# Clés candidates testées, par TOS et par flux (une liste de colonnes = une clé).
KEY_CANDIDATES = {
    "alpha": {"moves": [["move_id"], ["move_id", "move_status"]], "vessel_calls": [["call_no"]],
              "equipment": [["che_code"]], "downtimes": [["downtime_id"]], "yard_check": [["check_date"]],
              "initial_stock": [["container_no"], ["_container_norm"]]},
    "beta": {"moves": [["event_id"], ["event_id", "version"]], "vessel_calls": [["visit_id"], ["visit_id", "version"]],
             "equipment": [["equipment_id"]], "downtimes": [["downtime_id"]], "yard_check": [["as_of"]],
             "initial_stock": [["container_number"], ["_container_norm"]]},
    "gamma": {"moves": [["NUM_MVT"]], "vessel_calls": [["NUM_ESCALE"]], "equipment": [["CODE_ENGIN"]],
              "downtimes": [["NUM_ARRET"]], "yard_check": [["DATE_CONTROLE"]],
              "initial_stock": [["NUM_CONTENEUR"], ["_container_norm"]]},
}

EQUIPMENT_KEY = {"alpha": "che_code", "beta": "equipment_id", "gamma": "CODE_ENGIN"}
EQUIPMENT_MODEL = {"alpha": "model", "beta": "model", "gamma": "MODELE"}


# ---------------------------------------------------------------- formes (masques)

def mask_of(values: pd.Series) -> pd.Series:
    """Forme d'une valeur : chiffre -> 9, majuscule -> A, minuscule -> a, le reste est conservé."""
    return (values.str.replace(r"[0-9]", "9", regex=True)
                  .str.replace(r"[A-ZÀ-ÖØ-Þ]", "A", regex=True)
                  .str.replace(r"[a-zß-öø-ÿ]", "a", regex=True))


def mask_counts(series: pd.Series) -> pd.Series:
    """Nombre de valeurs par forme, de la plus fréquente à la plus rare (égalités par ordre alphabétique)."""
    counts = series.dropna().value_counts()
    if counts.empty:
        return pd.Series(dtype="int64")
    masks = mask_of(pd.Series(counts.index.astype(str), dtype="object"))
    merged = pd.Series(counts.to_numpy(), index=masks.to_numpy()).groupby(level=0).sum()
    return merged.sort_index().sort_values(ascending=False, kind="stable")


def dominant_mask(series: pd.Series) -> str | None:
    masks = mask_counts(series)
    return None if masks.empty else masks.index[0]


# ---------------------------------------------------------------- colonnes

def _numeric_summary(present: pd.Series) -> str | None:
    numbers = pd.to_numeric(present, errors="coerce")
    if numbers.notna().mean() < 0.99:
        return None
    return (f"numérique, min {fmt_number(numbers.min())}, médiane {fmt_number(numbers.median())}, "
            f"max {fmt_number(numbers.max())}")


def profile_columns(frame: pd.DataFrame, headers: dict[str, list[str]] | None = None) -> pd.DataFrame:
    """Une ligne par colonne source : valeurs absentes, valeurs distinctes, valeurs ou formes.

    Une colonne ajoutée en cours de période n'existe pas dans les fichiers plus anciens : avec les
    en-têtes, seules les lignes des fichiers qui la contiennent comptent, et la colonne le signale.
    """
    rows = []
    for column in source_columns(frame):
        series = frame[column]
        note = ""
        if headers is not None:
            has_column = frame["_file"].map(lambda name: column in headers[name])
            files_with, files_all = frame.loc[has_column, "_file"].nunique(), frame["_file"].nunique()
            if files_with < files_all:
                series = series[has_column]
                note = f" (colonne présente dans {files_with} fichiers sur {files_all})"
        present = series.dropna()
        counts = present.value_counts()
        if len(counts) <= MAX_CODES:
            kind = "valeurs"
            ordered = sorted(counts.items(), key=lambda item: (-item[1], str(item[0])))
            detail = ", ".join(f"`{value}` ({fmt_int(n)})" for value, n in ordered)
        else:
            kind = "formes"
            masks = mask_counts(present)
            shapes = ", ".join(f"`{m}` {fmt_pct(n, len(present))}" for m, n in masks.head(3).items())
            if len(masks) > 3:
                shapes += f" et {len(masks) - 3} autres"
            numeric = None if masks.index[0] in TEMPORAL else _numeric_summary(present)
            detail = f"{numeric} ; formes {shapes}" if numeric else f"formes {shapes}"
        rows.append({"column": column, "missing": len(series) - len(present),
                     "missing_pct": fmt_pct(len(series) - len(present), len(series)),
                     "distinct": len(counts), "kind": kind, "detail": detail + note})
    return pd.DataFrame(rows)


def _bounds(present: pd.Series, mask: str) -> tuple[str, str]:
    """Plus petite et plus grande valeur d'une colonne de date, au format d'origine."""
    if mask == "9999999999999":  # epoch en millisecondes : lecture en UTC
        stamps = pd.to_datetime(pd.to_numeric(present), unit="ms", utc=True)
        return stamps.min().strftime("%Y-%m-%dT%H:%M:%SZ"), stamps.max().strftime("%Y-%m-%dT%H:%M:%SZ")
    if mask == "99/99/9999":  # le tri du texte JJ/MM/AAAA ne suit pas le temps
        days = pd.to_datetime(present, format="%d/%m/%Y")
        return days.min().strftime("%d/%m/%Y"), days.max().strftime("%d/%m/%Y")
    return present.min(), present.max()


def profile_dates(frame: pd.DataFrame) -> pd.DataFrame:
    """Colonnes dont la forme dominante est une date ou une heure connue : format, valeurs hors format, bornes."""
    rows = []
    for column in source_columns(frame):
        present = frame[column].dropna()
        if present.empty:
            continue
        masks = mask_counts(present)
        if masks.index[0] not in TEMPORAL:
            continue
        dominant = masks.index[0]
        conforming = present[mask_of(present) == dominant]
        low, high = _bounds(conforming, dominant)
        rows.append({"column": column, "format": TEMPORAL[dominant], "mask": dominant,
                     "share": fmt_pct(int(masks.iloc[0]), len(present)),
                     "other": len(present) - int(masks.iloc[0]), "min": low, "max": high})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- clés candidates

def key_stats(frame: pd.DataFrame, columns: list[str]) -> dict:
    """Une clé est-elle unique dans un fichier ? d'un jour à l'autre ? d'une version à l'autre ?"""
    work = frame.copy()
    if "_container_norm" in columns:
        source = next(c for c in STOCK_CONTAINER.values() if c in work)
        work["_container_norm"] = work[source].map(lambda v: normalize_container(v) if pd.notna(v) else v)
    present = work.dropna(subset=columns)
    return {
        "key": " + ".join(c.removeprefix("_") for c in columns),
        "rows": len(work),
        "missing": len(work) - len(present),
        "distinct": len(present.drop_duplicates(subset=columns)),
        "repeated_in_file": int(present.duplicated(subset=["_file"] + columns).sum()),
        "in_several_days": int((present.groupby(columns)["_day"].nunique() > 1).sum()),
        "in_several_versions": int((present.groupby(columns + ["_day"])["_version"].nunique() > 1).sum()),
    }


def shared_between_terminals(data: dict, tos: str, terminals: tuple[str, ...], feed: str) -> int | None:
    """Identifiants présents dans les deux terminaux d'un même TOS (ADR 003) ; None s'il n'y en a qu'un."""
    if len(terminals) != 2:
        return None
    column = KEY_CANDIDATES[tos][feed][0][0]
    first, second = (set(data[(t, feed)][column].dropna()) for t in terminals)
    return len(first & second)


# ---------------------------------------------------------------- volumes et dépôts

def latest_version_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Lignes de la version la plus haute déposée pour chaque journée."""
    latest = frame.groupby("_day")["_version"].transform("max")
    return frame[frame["_version"] == latest]


def volumes(data: dict) -> pd.DataFrame:
    rows = []
    for (terminal, feed), frame in sorted(data.items()):
        per_file = frame.groupby("_file").size()
        rows.append({"terminal": terminal, "feed": feed, "files": len(per_file), "rows": len(frame),
                     "min": int(per_file.min()), "mean": float(per_file.mean()), "max": int(per_file.max()),
                     "latest_rows": len(latest_version_rows(frame))})
    return pd.DataFrame(rows)


def deposit_summary(files: list[DepositFile]) -> pd.DataFrame:
    """Par terminal : journées, fichiers de données, manifestes, versions, taille, retards de dépôt."""
    rows = []
    for terminal in sorted({f.terminal for f in files}):
        mine = [f for f in files if f.terminal == terminal]
        data_files = [f for f in mine if f.feed != "manifest"]
        manifests = [f for f in mine if f.feed == "manifest"]
        late_hours = []
        for f in manifests:
            if f.version == 1:
                deposited = to_paris(read_manifest(f)["deposited_at_utc"])
                next_day = (date.fromisoformat(f.day) + timedelta(days=1)).isoformat()
                midnight = pd.Timestamp(next_day, tz="Europe/Paris")
                late_hours.append((pd.Timestamp(deposited) - midnight).total_seconds() / 3600)
        late = pd.Series(late_hours)
        rows.append({
            "terminal": terminal, "days": len({f.day for f in mine}), "data_files": len(data_files),
            "manifests": len(manifests),
            "versions": ", ".join(f"v{v:02d} : {sum(1 for f in manifests if f.version == v)}"
                                  for v in sorted({f.version for f in manifests})),
            "megabytes": sum(f.path.stat().st_size for f in mine) / 1e6,
            "min_h": late.min(), "median_h": late.median(), "max_h": late.max(),
            "after_4h": int((late > 4).sum()), "two_days_or_more": int((late >= 24).sum()),
        })
    return pd.DataFrame(rows)


def encoding_checks(files: list[DepositFile]) -> pd.DataFrame:
    """Par terminal : fichiers de données illisibles en UTF-8, avec BOM, avec fins de ligne CRLF."""
    rows = []
    for terminal in sorted({f.terminal for f in files}):
        not_utf8 = bom = crlf = total = 0
        for f in (f for f in files if f.terminal == terminal and f.feed != "manifest"):
            raw = f.path.read_bytes()
            total += 1
            bom += raw.startswith(b"\xef\xbb\xbf")
            crlf += b"\r\n" in raw
            try:
                raw.decode("utf-8")
            except UnicodeDecodeError:
                not_utf8 += 1
        rows.append({"terminal": terminal, "files": total, "not_utf8": not_utf8, "bom": bom, "crlf": crlf})
    return pd.DataFrame(rows)


def manifest_checks(files: list[DepositFile], data: dict) -> pd.DataFrame:
    """Pour chaque fichier listé dans un manifeste : lignes lues contre `row_count`, taille, existence."""
    read_rows = {}
    for frame in data.values():
        read_rows.update(frame.groupby("_file").size().to_dict())
    records = []
    for f in files:
        if f.feed != "manifest":
            continue
        for entry in read_manifest(f)["files"]:
            path = f.path.parent / entry["name"]
            records.append({"terminal": f.terminal, "tos": f.tos, "manifest": f.name, "file": entry["name"],
                            "exists": path.exists(),
                            "rows_ok": read_rows.get(entry["name"]) == entry["row_count"],
                            "size_ok": path.exists() and path.stat().st_size == entry["size_bytes"],
                            "sha_ok": path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]})
    return pd.DataFrame(records)


# ---------------------------------------------------------------- contrôles de contenu

def container_forms(frame: pd.DataFrame, column: str) -> dict:
    """Formes des numéros de conteneur reçus, et part de numéros valides une fois normalisés."""
    present = frame[column].dropna()
    verdict = {value: is_valid_container(value) for value in present.unique()}
    valid = present.map(verdict).astype(bool)
    return {"forms": mask_counts(present), "rows": len(present),
            "invalid": int((~valid).sum()), "distinct_invalid": int(sum(not v for v in verdict.values()))}


def imo_validity(frame: pd.DataFrame, column: str) -> dict:
    present = frame[column].dropna()
    verdict = {value: is_valid_imo(value) for value in present.unique()}
    return {"rows": len(present), "invalid_rows": int((~present.map(verdict).astype(bool)).sum()),
            "distinct": len(verdict), "distinct_invalid": int(sum(not v for v in verdict.values())),
            "forms": mask_counts(present)}


def equipment_history(frame: pd.DataFrame, tos: str) -> pd.DataFrame:
    """Engins qui n'apparaissent pas toute la période, ou qui changent de modèle (matière du SCD2)."""
    code, model = EQUIPMENT_KEY[tos], EQUIPMENT_MODEL[tos]
    total_days = frame.groupby("_terminal")["_day"].nunique()
    grouped = frame.groupby(["_terminal", code]).agg(first_day=("_day", "min"), last_day=("_day", "max"),
                                                      days=("_day", "nunique"), models=(model, "nunique")).reset_index()
    grouped["period_days"] = grouped["_terminal"].map(total_days)
    odd = grouped[(grouped["days"] < grouped["period_days"]) | (grouped["models"] > 1)]
    return odd.rename(columns={"_terminal": "terminal", code: "code"}).reset_index(drop=True)
