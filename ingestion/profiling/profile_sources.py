"""Profilage des trois sources simulées : fiches par TOS et rapprochement des anomalies.

    python ingestion/profiling/profile_sources.py

Lit `generator/output/landing/` (les dépôts tels que reçus) et, pour le rapprochement seulement,
`generator/output/_truth/anomalies.csv`. Écrit dans `docs/profiling/` : `fiche_alpha.md`,
`fiche_beta.md`, `fiche_gamma.md` et `rapprochement_anomalies.md`. Le script ne modifie jamais
`landing/`. Relancé sur les mêmes données, il redonne les mêmes fichiers.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import anomaly_detectors as D
import markdown_report as R
import profiling_tables as T
import reconciliation as Rec
from deposit_reader import TOS_OF_TERMINAL, discover, headers_by_file, load_all

REPO = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--landing", type=Path, default=REPO / "generator/output/landing")
    parser.add_argument("--truth", type=Path, default=REPO / "generator/output/_truth/anomalies.csv")
    parser.add_argument("--out", type=Path, default=REPO / "docs/profiling")
    args = parser.parse_args(argv)

    if not args.landing.is_dir():
        print(f"Dossier introuvable : {args.landing}. Lancer d'abord generator/generate.py.", file=sys.stderr)
        return 2

    files = discover(args.landing)
    data = load_all(files)
    print(f"{len(files)} fichiers lus, {sum(len(f) for f in data.values())} lignes")

    found = D.run_all(files, data, TOS_OF_TERMINAL)
    tables = {"deposits": T.deposit_summary(files), "volumes": T.volumes(data),
              "manifest_checks": T.manifest_checks(files, data),
              "encoding": T.encoding_checks(files)}
    headers = headers_by_file(files)

    pages = {f"fiche_{tos}.md": R.render_fiche(tos, data, headers, found, tables) for tos in ("alpha", "beta", "gamma")}
    if args.truth.is_file():
        recon = Rec.reconcile(found, Rec.read_truth(args.truth), D.corrected_ids(data))
        pages["rapprochement_anomalies.md"] = R.render_reconciliation(recon, data)
        s = recon.summary
        print(f"Rapprochement : {s['expected'].sum()} lignes attendues, {s['found'].sum()} retrouvées, "
              f"{s['missing'].sum()} non retrouvées, {s['unexplained'].sum()} en plus et inexpliquées")
    else:
        print(f"Vérité terrain absente ({args.truth}) : rapprochement non écrit", file=sys.stderr)

    args.out.mkdir(parents=True, exist_ok=True)
    for name, text in pages.items():
        (args.out / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"écrit : {args.out / name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
