"""Écriture dans Snowflake avec `TOP_LOADER` : objets d'ingestion, chargement d'un dépôt, journal.

Un dépôt se charge en tout ou rien, dans une transaction explicite (décision 12 du J6) :
`BEGIN`, un `COPY INTO` par fichier, le `COPY INTO` du manifeste, le comptage des lignes de
l'exécution (LOAD_ID) comparé à `row_count`, puis `COMMIT`. Au moindre écart : `ROLLBACK`.
Le DDL (`CREATE ... IF NOT EXISTS`) reste hors de toute transaction : dans Snowflake, une
instruction DDL valide implicitement la transaction en cours.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import snowflake.connector

from . import contract, sql
from .checks import FileCheck
from .deposit import Deposit, ManifestRef
from .journal import FAILED, LOADED, LoadMismatch, LogRow
from .settings import DATABASE, LOADER_ROLE, WAREHOUSE, Settings

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"


def connect(settings: Settings, query_tag: str):
    """Session de `TOP_SERVICE` avec `TOP_LOADER`. Fuseau de session en UTC : sans lui, les
    `CURRENT_TIMESTAMP()` (LOGGED_AT) prennent le fuseau par défaut du compte (America/Los_Angeles)."""
    return snowflake.connector.connect(
        account=settings.account,
        user=settings.service_user,
        authenticator="SNOWFLAKE_JWT",
        private_key_file=str(settings.private_key_path),
        role=LOADER_ROLE,
        warehouse=WAREHOUSE,
        database=DATABASE,
        query_tag=query_tag,
        timezone="UTC",
        autocommit=True,
    )


def set_query_tag(conn, tag: str) -> None:
    # Le tag est un JSON d'identifiants techniques (sql.query_tag) : aucune apostrophe possible.
    if "'" in tag:
        raise ValueError("query_tag invalide")
    conn.cursor().execute(f"ALTER SESSION SET QUERY_TAG = '{tag}'")


def apply_ddl(conn) -> list[str]:
    """Crée ce qui manque, fichier par fichier dans l'ordre des noms. Ne modifie ni ne supprime rien."""
    applied = []
    for path in sorted(SQL_DIR.glob("*.sql")):
        conn.execute_string(path.read_text(encoding="utf-8"), remove_comments=True, return_cursors=False)
        applied.append(path.name)
    return applied


def processed_manifests(conn) -> set[str]:
    cur = conn.cursor()
    cur.execute(sql.processed_manifests())
    return {row[0] for row in cur.fetchall()}


def write_log(conn, load_id: str, run_date: date, deposit_ref: ManifestRef,
              deposited_at: datetime | None, rows: list[LogRow]) -> None:
    """Écrit des lignes du journal dans la session courante.

    Appelée dans la transaction pour un chargement réussi, et hors transaction (après le ROLLBACK)
    pour un refus ou un échec, qui restent ainsi tracés.
    """
    params = [
        (
            load_id, run_date.isoformat(), deposit_ref.path, deposit_ref.tos, deposit_ref.terminal,
            deposit_ref.business_date.isoformat(), deposit_ref.version,
            deposited_at.strftime("%Y-%m-%d %H:%M:%S") if deposited_at else None,
            row.file_name, row.feed, row.status, row.reason[:1000], row.expected[:1000], row.observed[:1000],
            row.rows_expected, row.rows_loaded, row.alert[:1000] or None,
        )
        for row in rows
    ]
    conn.cursor().executemany(sql.insert_load_log(), params)


def load_deposit(conn, deposit: Deposit, checks: list[FileCheck], load_id: str, loaded_at: datetime,
                 run_date: date) -> list[LogRow]:
    """Charge un dépôt contrôlé, en tout ou rien. Renvoie les lignes du journal (statut LOADED).

    Les lignes LOADED du journal sont écrites dans la même transaction que les données : un
    dépôt chargé a toujours sa trace, et une trace LOADED a toujours ses données.
    Lève `LoadMismatch` si un comptage diffère du manifeste, ou l'erreur Snowflake d'un COPY INTO ;
    dans les deux cas la transaction est annulée avant de lever.
    """
    cur = conn.cursor()
    cur.execute("BEGIN")
    try:
        for check in checks:
            cur.execute(sql.copy_file(deposit.ref.tos, check.listed.feed, check.listed.path, load_id, loaded_at))
        cur.execute(sql.copy_manifest(deposit.ref.path, load_id, loaded_at))

        loaded: dict[str, int] = {}
        tables = {contract.table_of(deposit.ref.tos, c.listed.feed) for c in checks} | {sql.MANIFESTS_TABLE}
        for table in sorted(tables):
            cur.execute(sql.count_loaded(table, load_id))
            loaded.update({name: count for name, count in cur.fetchall()})

        rows: list[LogRow] = []
        mismatch = False
        for check in checks:
            got = loaded.get(check.listed.name, 0)
            ok = got == check.listed.row_count
            mismatch |= not ok
            rows.append(LogRow(
                check.listed.name, check.listed.feed, LOADED if ok else FAILED,
                "" if ok else "lignes chargées dans Snowflake différentes du manifeste",
                str(check.listed.row_count), str(got), check.listed.row_count, got,
                " | ".join(a.reason for a in check.alerts),
            ))
        manifest_name = deposit.ref.path.rsplit("/", 1)[1]
        if loaded.get(manifest_name, 0) != 1:
            mismatch = True
            rows.append(LogRow(manifest_name, None, FAILED, "manifeste non chargé dans MANIFESTS", "1",
                               str(loaded.get(manifest_name, 0))))
        if mismatch:
            raise LoadMismatch(rows)
        write_log(conn, load_id, run_date, deposit.ref, deposit.deposited_at_utc, rows)
        cur.execute("COMMIT")
        return rows
    except BaseException:
        cur.execute("ROLLBACK")
        raise
