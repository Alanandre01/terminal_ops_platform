"""Générateur des sources simulées d'Ostrea Terminals (generator/SPEC.md).

    python generator/generate.py --start 2026-10-01 --days 61 --seed 42

Écrit dans generator/output/ : landing/ (dépôts des TOS), legacy/ (extraits de l'ancien
reporting, si le module legacy_quirks existe) et _truth/ (anomalies injectées, stock par jour).
La simulation couvre toujours les 61 journées : --days ne limite que les journées écrites, et
les 30 premières journées sont identiques avec --days 30 et --days 61.
"""

from __future__ import annotations

import argparse
import csv
import io
import shutil
import sys
import time
from datetime import date
from pathlib import Path

import config as C
from deposits import anomaly_file, write_terminal
from feeds import TerminalFeeds
from legacy_interface import Builder
from legacy_output import load_builder, write_legacy
from simulation import simulate

DEFAULT_OUTPUT = Path(__file__).resolve().parent / "output"
_NO_BUILDER = object()


def _csv(header: list[str], rows: list[list]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def generate(seed: int = 42, days: int = C.PERIOD_DAYS, output: Path = DEFAULT_OUTPUT,
             legacy_builder: Builder | None | object = _NO_BUILDER, log=print) -> dict:
    """Produit tous les fichiers. legacy_builder permet aux tests de fournir un faux module."""
    if not 1 <= days <= C.PERIOD_DAYS:
        raise ValueError(f"--days doit être entre 1 et {C.PERIOD_DAYS}")
    output = Path(output)
    for sub in ("landing", "legacy", "_truth"):
        shutil.rmtree(output / sub, ignore_errors=True)
    builder = load_builder() if legacy_builder is _NO_BUILDER else legacy_builder
    if builder is None:
        log("legacy_quirks absent : extraits de l'ancien reporting non générés")

    anomaly_rows: list[list] = []
    stock_rows: list[list] = []
    summary = {"terminals": {}, "legacy_files": 0}
    for terminal, cfg in C.TERMINALS.items():
        started = time.perf_counter()
        truth = simulate(terminal, seed)
        feeds = TerminalFeeds(truth, seed)
        anomalies = write_terminal(feeds, output, seed, days)
        for anomaly in anomalies:
            anomaly_rows.append([anomaly.anomaly_type, anomaly.terminal, anomaly.business_date.isoformat(),
                                 anomaly_file(anomaly, cfg.tos, feeds.effective_versions),
                                 anomaly.record_id, anomaly.detail])
        for day in C.period_days(count=days):
            count, teu = truth.yard_end_of_day[day]
            stock_rows.append([terminal, day.isoformat(), count, f"{teu:.2f}", cfg.capacity_teu,
                               f"{100 * teu / cfg.capacity_teu:.1f}"])
        if builder is not None:
            summary["legacy_files"] += write_legacy(feeds, builder, output, seed, days)
        summary["terminals"][terminal] = {"moves": len(truth.moves), "anomalies": len(anomalies)}
        log(f"{terminal} : {len(truth.moves)} mouvements, {len(anomalies)} anomalies, "
            f"{time.perf_counter() - started:.1f} s")

    truth_dir = output / "_truth"
    truth_dir.mkdir(parents=True, exist_ok=True)
    anomaly_rows.sort(key=lambda r: (r[1], r[2], r[0], r[3], r[4]))
    (truth_dir / "anomalies.csv").write_bytes(
        _csv(["anomaly_type", "terminal", "business_date", "file_name", "record_id", "detail"], anomaly_rows))
    (truth_dir / "yard_stock.csv").write_bytes(
        _csv(["terminal", "business_date", "container_count", "teu_count", "capacity_teu", "occupancy_pct"],
             stock_rows))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", type=date.fromisoformat, default=C.PERIOD_FIRST,
                        help="première journée, toujours 2026-10-01")
    parser.add_argument("--days", type=int, default=C.PERIOD_DAYS, help="nombre de journées écrites (1 à 61)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    if args.start != C.PERIOD_FIRST:
        parser.error("la simulation commence toujours le 2026-10-01 (stock initial et dates des anomalies)")
    generate(seed=args.seed, days=args.days, output=args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
