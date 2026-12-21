"""Petits dépôts écrits à la main pour les tests du chargeur (aucune génération des 61 journées)."""

from __future__ import annotations

import hashlib
import json

from ingestion.loader import contract

ALPHA_MOVES = ",".join(contract.CSV_COLUMNS[("alpha", "moves")])


def csv_bytes(header: str, *rows: str, encoding: str = "utf-8") -> bytes:
    return ("\n".join((header,) + rows) + "\n").encode(encoding)


def alpha_file(feed: str, rows: int = 1) -> bytes:
    columns = contract.CSV_COLUMNS[("alpha", feed)]
    return csv_bytes(",".join(columns), *[",".join(f"v{i}" for _ in columns) for i in range(rows)])


def manifest(tos: str, terminal: str, day: str, version: int, deposited: str, files: dict[str, bytes],
             rows: dict[str, int] | None = None, sha_override: dict[str, str] | None = None) -> bytes:
    compact = day.replace("-", "")
    ext = contract.EXTENSION[tos]
    entries = []
    for feed, raw in files.items():
        if tos == "beta":
            count = sum(1 for line in raw.decode().split("\n") if line)
        else:
            count = max(raw.decode(contract.CSV_DIALECT[tos][1]).count("\n") - 1, 0)
        entries.append({
            "name": f"{terminal}_{feed}_{compact}_v{version:02d}.{ext}",
            "feed": feed,
            "row_count": (rows or {}).get(feed, count),
            "size_bytes": len(raw),
            "sha256": (sha_override or {}).get(feed, hashlib.sha256(raw).hexdigest()),
        })
    data = {
        "tos": tos, "terminal": terminal, "business_date": day, "version": version,
        "period_start_utc": "", "period_end_utc": "", "deposited_at_utc": deposited, "files": entries,
    }
    return json.dumps(data, indent=2).encode("utf-8")


def deposit_paths(tos: str, terminal: str, day: str, version: int, feeds) -> tuple[str, dict[str, str]]:
    compact = day.replace("-", "")
    directory = f"tos={tos}/terminal={terminal}/date={day}"
    ext = contract.EXTENSION[tos]
    manifest_path = f"{directory}/{terminal}_manifest_{compact}_v{version:02d}.json"
    return manifest_path, {f: f"{directory}/{terminal}_{f}_{compact}_v{version:02d}.{ext}" for f in feeds}


def alpha_deposit(terminal: str, day: str, version: int, deposited: str, store: dict[str, bytes],
                  feeds=contract.DAILY_FEEDS, **manifest_kwargs) -> str:
    """Écrit un dépôt Alpha complet dans `store` (chemin -> octets) ; renvoie le chemin du manifeste."""
    files = {feed: alpha_file(feed, rows=2) for feed in feeds}
    manifest_path, paths = deposit_paths("alpha", terminal, day, version, feeds)
    for feed, path in paths.items():
        store[path] = files[feed]
    store[manifest_path] = manifest("alpha", terminal, day, version, deposited, files, **manifest_kwargs)
    return manifest_path
