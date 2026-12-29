"""Construit le schéma de `TOP_RAW` (story 7) à partir de `ingestion/loader/contract.py`.

Les colonnes viennent du contrat, la même source que les tables de `ingestion/sql/` (un test vérifie
que les deux concordent) : l'image ne peut pas s'écarter des tables. Écrit `top_raw.dot`, puis
`top_raw.png` si Graphviz (`dot`) est installé.

    python docs/diagrams/build_top_raw.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from ingestion.loader import contract, sql  # noqa: E402

TOS_LABEL = {"alpha": "Alpha (T1, T2) - CSV ',' UTF-8", "beta": "Beta (T3) - JSON lines", "gamma": "Gamma (T4) - CSV ';' Windows-1252"}
TOS_COLOR = {"alpha": "#dbeafe", "beta": "#dcfce7", "gamma": "#fef3c7"}
INGESTION_COLOR = "#ede9fe"
METADATA_LINE = "+ SOURCE_FILE, SOURCE_ROW_NUMBER, LOADED_AT, LOAD_ID"

MANIFESTS_COLUMNS = [("RECORD", "VARIANT")] + [
    ("SOURCE_FILE", "VARCHAR"), ("SOURCE_ROW_NUMBER", "NUMBER"), ("LOADED_AT", "TIMESTAMP_TZ"), ("LOAD_ID", "VARCHAR(36)"),
]
LOAD_LOG_TYPES = {
    "LOAD_ID": "VARCHAR(36)", "RUN_BUSINESS_DATE": "DATE", "BUSINESS_DATE": "DATE", "VERSION": "NUMBER",
    "DEPOSITED_AT_UTC": "TIMESTAMP_NTZ", "ROWS_EXPECTED": "NUMBER", "ROWS_LOADED": "NUMBER",
}


def table_node(name: str, title: str, rows: list[tuple[str, str]], color: str, footer: str = "") -> str:
    cells = [f'<TR><TD BGCOLOR="{color}" COLSPAN="2"><B>{escape(title)}</B></TD></TR>']
    for column, kind in rows:
        cells.append(f'<TR><TD ALIGN="LEFT">{escape(column)}</TD><TD ALIGN="LEFT"><FONT COLOR="#6b7280">{escape(kind)}</FONT></TD></TR>')
    if footer:
        cells.append(f'<TR><TD COLSPAN="2" ALIGN="LEFT"><FONT COLOR="#6b7280" POINT-SIZE="9">{escape(footer)}</FONT></TD></TR>')
    label = '<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="3">' + "".join(cells) + "</TABLE>>"
    return f'    "{name}" [shape=plain, label={label}];'


def raw_rows(tos: str, feed: str) -> list[tuple[str, str]]:
    rows = []
    known = {c.upper() for c in contract.KNOWN_ADDED_COLUMNS.get((tos, feed), ())}
    for column in contract.loaded_columns(tos, feed):
        if tos == "beta":
            rows.append((column, "VARIANT"))
        elif column in known:
            rows.append((column, "VARCHAR (ajoutée)"))
        else:
            rows.append((column, "VARCHAR"))
    return rows


def build() -> str:
    lines = [
        "digraph top_raw {",
        '    graph [rankdir=TB, newrank=true, compound=true, fontname="DejaVu Sans", fontsize=14, nodesep=0.3, ranksep=0.5, '
        'label="TOP_RAW - couche brute (story 7, J6). Colonnes générées depuis ingestion/loader/contract.py\\n ", labelloc=t];',
        '    node [fontname="DejaVu Sans", fontsize=10];',
        '    edge [fontname="DejaVu Sans", fontsize=9, color="#4b5563"];',
        "",
        '    s3 [shape=cylinder, style=filled, fillcolor="#f3f4f6", label="S3\\nostrea-terminals-data/landing/\\n(lecture seule, jamais réécrit)"];',
        '    integration [shape=box, style="rounded,filled", fillcolor="#f3f4f6", '
        'label="Intégration TOP_S3_LANDING\\nrôle IAM ostrea-terminals-snowflake-landing\\n(boundary ostrea-terminals-boundary)"];',
        "",
        "    subgraph cluster_ingestion {",
        '        label="TOP_RAW.INGESTION"; style="rounded,filled"; fillcolor="#faf5ff"; color="#a78bfa";',
        '        stage [shape=box, style="rounded,filled", fillcolor="white", '
        'label="Stage LANDING\\nfile formats : ALPHA_CSV, GAMMA_CSV,\\nBETA_JSONL, MANIFEST_JSON"];',
        "    " + table_node("manifests", "MANIFESTS", MANIFESTS_COLUMNS, INGESTION_COLOR, "un manifeste par dépôt chargé"),
        "    " + table_node("load_log", "LOAD_LOG",
                   [(c, LOAD_LOG_TYPES.get(c, "VARCHAR")) for c in sql.LOAD_LOG_COLUMNS] + [("LOGGED_AT", "TIMESTAMP_TZ")],
                   INGESTION_COLOR, "une ligne par fichier listé et par tentative"),
        "    }",
        "    { rank=same; s3; integration; stage; }",
    ]
    for tos in ("alpha", "beta", "gamma"):
        lines += [
            "",
            f"    subgraph cluster_{tos} {{",
            f'        label="TOP_RAW.{contract.schema_of(tos)} - {TOS_LABEL[tos]}"; style="rounded,filled"; '
            f'fillcolor="#fafafa"; color="#9ca3af";',
        ]
        for feed in contract.FEEDS:
            lines.append("    " + table_node(f"{tos}_{feed}", feed.upper(), raw_rows(tos, feed), TOS_COLOR[tos], METADATA_LINE))
        # Deux colonnes de trois tables par schéma, pour garder l'image compacte.
        lines.append(f"        {tos}_moves -> {tos}_equipment -> {tos}_yard_check [style=invis];")
        lines.append(f"        {tos}_vessel_calls -> {tos}_downtimes -> {tos}_initial_stock [style=invis];")
        lines.append("    }")
    lines += [
        "",
        '    legend [shape=note, style=filled, fillcolor="#fffbeb", fontsize=10, label="Chaque table brute porte aussi :\\l'
        '  SOURCE_FILE  VARCHAR  METADATA$FILENAME (landing/tos=...)\\l'
        '  SOURCE_ROW_NUMBER  NUMBER  METADATA$FILE_ROW_NUMBER (1 = 1re ligne de données)\\l'
        '  LOADED_AT  TIMESTAMP_TZ  début du run\\l'
        '  LOAD_ID  VARCHAR(36)  exécution du chargeur\\l\\l'
        'LOAD_LOG.STATUS : LOADED, REFUSED, FAILED,\\l'
        '  RELOADED, RELOAD_FAILED (rechargement explicite)\\l\\l'
        'Aucune clé étrangère déclarée. Liens logiques :\\l'
        '  table brute.LOAD_ID = LOAD_LOG.LOAD_ID\\l'
        '  nom de fichier de SOURCE_FILE = LOAD_LOG.FILE_NAME\\l'
        '  MANIFESTS.SOURCE_FILE = landing/ || LOAD_LOG.MANIFEST_FILE\\l"];',
        "",
        '    s3 -> integration [label="lit"];',
        '    integration -> stage [label="STORAGE_INTEGRATION"];',
        '    stage -> manifests [label="COPY INTO"];',
        '    manifests -> load_log [style=dashed, arrowhead=none, label="LOAD_ID"];',
        "    { rank=same; manifests; load_log; legend; }",
    ]
    for tos in ("alpha", "beta", "gamma"):
        lines.append(f'    stage -> {tos}_moves [lhead=cluster_{tos}, label="COPY INTO\\n(un par fichier)"];')
    lines += [
        "    { rank=same; alpha_moves; alpha_vessel_calls; beta_moves; beta_vessel_calls; gamma_moves; gamma_vessel_calls; }",
        "    manifests -> alpha_moves [style=invis];",
        "}",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    dot_path = HERE / "top_raw.dot"
    dot_path.write_text(build(), encoding="utf-8", newline="\n")
    print(f"Écrit : {dot_path.name}")
    if shutil.which("dot") is None:
        print("Graphviz absent : top_raw.png non régénéré")
        return 0
    subprocess.run(["dot", "-Tpng", "-Gdpi=110", str(dot_path), "-o", str(HERE / "top_raw.png")], check=True)
    print("Écrit : top_raw.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
