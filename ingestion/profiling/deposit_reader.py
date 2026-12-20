"""Lecture des dépôts de `landing/` en tableaux de texte, sans aucun typage.

Tout est lu comme du texte : le but du profilage est de voir les formats bruts, pas de les
corriger. Une valeur absente vaut `pd.NA` (champ vide en CSV, `null` en JSON).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

# <terminal>_<flux>_<AAAAMMJJ>_v<NN>.<extension>
FILE_NAME = re.compile(r"^(T\d)_([a-z_]+)_(\d{8})_v(\d{2})\.(csv|jsonl|json)$")

TOS_OF_TERMINAL = {"T1": "alpha", "T2": "alpha", "T3": "beta", "T4": "gamma"}
TERMINALS_OF_TOS = {"alpha": ("T1", "T2"), "beta": ("T3",), "gamma": ("T4",)}
FEEDS = ("moves", "vessel_calls", "equipment", "downtimes", "yard_check", "initial_stock")

# Séparateur et encodage des CSV de chaque TOS (accord d'interface, section 4).
CSV_FORMAT = {"alpha": (",", "utf-8"), "gamma": (";", "cp1252")}

# Colonnes de traçabilité ajoutées à chaque ligne lue.
META = ("_terminal", "_day", "_version", "_file", "_line")


@dataclass(frozen=True)
class DepositFile:
    path: Path
    tos: str
    terminal: str
    feed: str  # un des FEEDS, ou "manifest"
    day: str  # AAAA-MM-JJ, journée couverte (dossier date=)
    version: int

    @property
    def name(self) -> str:
        return self.path.name


def discover(landing: Path) -> list[DepositFile]:
    """Tous les fichiers de `landing/`, manifestes compris, triés par terminal, journée, flux, version."""
    found = []
    for path in sorted(landing.rglob("*")):
        if not path.is_file():
            continue
        match = FILE_NAME.match(path.name)
        if match is None:
            raise ValueError(f"Nom de fichier hors accord d'interface : {path}")
        terminal, feed, compact_day, version, _ = match.groups()
        day = f"{compact_day[:4]}-{compact_day[4:6]}-{compact_day[6:]}"
        found.append(DepositFile(path, TOS_OF_TERMINAL[terminal], terminal, feed, day, int(version)))
    return sorted(found, key=lambda f: (f.terminal, f.day, f.feed, f.version))


def read_manifest(file: DepositFile) -> dict:
    return json.loads(file.path.read_text(encoding="utf-8"))


def _flatten(prefix: str, value: dict) -> dict:
    """{"container": {"number": "X"}} devient {"container_number": "X"}."""
    flat = {}
    for key, item in value.items():
        name = f"{prefix}_{key}" if prefix else key
        if isinstance(item, dict):
            flat.update(_flatten(name, item))
        else:
            flat[name] = item
    return flat


def header_of(file: DepositFile) -> list[str]:
    """Colonnes d'un fichier telles qu'écrites : en-tête CSV, ou clés du premier objet JSON."""
    if file.tos == "beta":
        with file.path.open(encoding="utf-8") as handle:
            return list(_flatten("", json.loads(handle.readline())))
    separator, encoding = CSV_FORMAT[file.tos]
    with file.path.open(encoding=encoding) as handle:
        return handle.readline().rstrip("\n").split(separator)


def _json_scalar(value):
    """Texte brut d'une valeur JSON : les décimaux gardent leurs 3 décimales (`24.180`)."""
    if value is None:
        return pd.NA
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def read_deposit(file: DepositFile) -> pd.DataFrame:
    """Un fichier de données en tableau de texte, avec les colonnes de traçabilité `_*`."""
    if file.tos == "beta":
        records = []
        with file.path.open(encoding="utf-8") as handle:
            for line in handle:
                obj = json.loads(line, parse_float=str, parse_int=str)
                records.append({k: _json_scalar(v) for k, v in _flatten("", obj).items()})
        frame = pd.DataFrame(records, dtype="object")
    else:
        separator, encoding = CSV_FORMAT[file.tos]
        frame = pd.read_csv(file.path, sep=separator, encoding=encoding, dtype="object",
                            keep_default_na=False, na_values=[""])
    frame["_terminal"] = file.terminal
    frame["_day"] = file.day
    frame["_version"] = file.version
    frame["_file"] = file.name
    frame["_line"] = range(1, len(frame) + 1)
    return frame


def load_feed(files: list[DepositFile], terminal: str, feed: str) -> pd.DataFrame:
    """Toutes les versions de tous les fichiers d'un flux pour un terminal."""
    frames = [read_deposit(f) for f in files if f.terminal == terminal and f.feed == feed]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def load_all(files: list[DepositFile]) -> dict[tuple[str, str], pd.DataFrame]:
    """{(terminal, flux): lignes de toutes les journées et de toutes les versions}."""
    return {(t, feed): load_feed(files, t, feed) for t in TOS_OF_TERMINAL for feed in FEEDS}


def headers_by_file(files: list[DepositFile]) -> dict[str, list[str]]:
    """{nom de fichier: colonnes écrites}, pour savoir quelles colonnes un fichier contient vraiment."""
    return {f.name: header_of(f) for f in files if f.feed != "manifest"}


def source_columns(frame: pd.DataFrame) -> list[str]:
    return [c for c in frame.columns if c not in META]
