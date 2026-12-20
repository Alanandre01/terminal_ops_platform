"""Construit dbt/seeds/ref_unlocode.csv à partir du fichier UN/LOCODE code-list.csv.

Le fichier source n'est pas dans le repo (7 Mo, licence des données peu claire : voir docs/referentiels.md).
Usage :
    python ingestion/referentials/build_ref_unlocode.py <code-list.csv> [--out dbt/seeds/ref_unlocode.csv]

Périmètre (décision du 20 décembre 2026) : les quatre ports du projet, FRLEH, FRFOS, FRDKK et FRMTX. Un premier choix
(les 815 ports maritimes français) a été réduit à cause de la licence des données, peu claire : voir docs/referentiels.md.
Le script échoue si l'un des quatre ports manque ou n'a pas la fonction de port maritime (premier caractère 1).
Le script est déterministe : même fichier source, même seed, à l'octet près (fins de ligne LF).
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

PORTS = ("FRDKK", "FRFOS", "FRLEH", "FRMTX")  # T3, T2, T1, T4
SEED_COLUMNS = [
    "locode", "country_code", "location_code", "name", "name_without_diacritics",
    "subdivision", "status", "function", "coordinates", "last_update_yymm",
]


def seed_rows(source_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Garde les quatre ports du projet, triés par code. Échoue si l'un manque ou n'est pas un port maritime."""
    rows = []
    for row in source_rows:
        if row["Country"] + row["Location"] not in PORTS:
            continue
        rows.append({
            "locode": row["Country"] + row["Location"],
            "country_code": row["Country"],
            "location_code": row["Location"],
            "name": row["Name"],
            "name_without_diacritics": row["NameWoDiacritics"],
            "subdivision": row["Subdivision"],
            "status": row["Status"],
            "function": row["Function"],
            "coordinates": row["Coordinates"],
            "last_update_yymm": row["Date"],
        })
    missing = set(PORTS) - {r["locode"] for r in rows}
    if missing:
        raise ValueError(f"ports absents du fichier source : {sorted(missing)}")
    not_ports = [r["locode"] for r in rows if not r["function"].startswith("1")]
    if not_ports:
        raise ValueError(f"ports sans la fonction port maritime : {not_ports}")
    return sorted(rows, key=lambda r: r["locode"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path, help="code-list.csv du UN/LOCODE")
    parser.add_argument("--out", type=Path, default=Path("dbt/seeds/ref_unlocode.csv"))
    args = parser.parse_args()

    with args.source.open(encoding="utf-8", newline="") as handle:
        rows = seed_rows(list(csv.DictReader(handle)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SEED_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} lignes écrites dans {args.out}")


if __name__ == "__main__":
    main()
