"""Écriture dans Snowflake avec `TOP_LOADER` : objets d'ingestion, chargement d'un dépôt, journal.

Un dépôt se charge en tout ou rien, dans une transaction explicite (décision 12 du J6) :
`BEGIN`, un `COPY INTO` par fichier, le `COPY INTO` du manifeste, le comptage des lignes de
l'exécution (LOAD_ID) comparé à `row_count`, puis `COMMIT`. Au moindre écart : `ROLLBACK`.
Le DDL (`CREATE ... IF NOT EXISTS`) reste hors de toute transaction : dans Snowflake, une
instruction DDL valide implicitement la transaction en cours.

Un rechargement explicite (`reload_reason`) suit le même chemin, avec un `DELETE` par fichier avant
les `COPY INTO`, qui passent alors en `FORCE = TRUE`. Une instruction en échec laisse la transaction
ouverte : c'est le `ROLLBACK` explicite qui rend les lignes supprimées.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path

import snowflake.connector

from . import contract, sql
from .checks import FileCheck
from .deposit import Deposit, ManifestRef
from .journal import FAILED, LOADED, RELOAD_FAILED, RELOADED, LoadMismatch, LogRow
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


def feed_history(conn) -> list[tuple[str, date, str | None, str, date]]:
    cur = conn.cursor()
    cur.execute(sql.feed_history())
    return [tuple(row) for row in cur.fetchall()]


def manifest_history(conn, manifest_path: str) -> list[tuple[str, date, date]]:
    cur = conn.cursor()
    cur.execute(sql.manifest_history(), (manifest_path,))
    return [tuple(row) for row in cur.fetchall()]


@dataclass(frozen=True)
class FileState:
    rows: int
    data_hash: int
    full_hash: int


def deposit_state(conn, deposit: Deposit) -> dict[str, FileState]:
    """Ce que `TOP_RAW` contient pour chaque fichier d'un dépôt, manifeste compris. Lecture seule."""
    targets = [(f.name, contract.table_of(deposit.ref.tos, f.feed), contract.loaded_columns(deposit.ref.tos, f.feed), f.path)
               for f in deposit.files]
    targets.append((deposit.ref.path.rsplit("/", 1)[1], sql.MANIFESTS_TABLE, ("RECORD",), deposit.ref.path))
    cur = conn.cursor()
    state = {}
    for name, table, columns, path in targets:
        cur.execute(sql.file_state(table, columns, path))
        state[name] = FileState(*cur.fetchone())
    return state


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
                 run_date: date, reload_reason: str | None = None) -> list[LogRow]:
    """Charge un dépôt contrôlé, en tout ou rien. Renvoie les lignes du journal (statut LOADED ou RELOADED).

    Avec `reload_reason`, les lignes déjà en place pour ces fichiers sont supprimées puis rechargées
    dans la même transaction, et le motif est écrit dans le journal.

    Les lignes LOADED du journal sont écrites dans la même transaction que les données : un
    dépôt chargé a toujours sa trace, et une trace LOADED a toujours ses données.
    Lève `LoadMismatch` si un comptage diffère du manifeste, ou l'erreur Snowflake d'un COPY INTO ;
    dans les deux cas la transaction est annulée avant de lever.
    """
    reloading = reload_reason is not None
    done, failed = (RELOADED, RELOAD_FAILED) if reloading else (LOADED, FAILED)
    cur = conn.cursor()
    cur.execute("BEGIN")
    try:
        deleted: dict[str, int] = {}
        if reloading:
            for check in checks:
                cur.execute(sql.delete_file(contract.table_of(deposit.ref.tos, check.listed.feed), check.listed.path))
                deleted[check.listed.name] = cur.rowcount
            cur.execute(sql.delete_file(sql.MANIFESTS_TABLE, deposit.ref.path))
        for check in checks:
            cur.execute(sql.copy_file(deposit.ref.tos, check.listed.feed, check.listed.path, load_id, loaded_at,
                                      force=reloading))
        cur.execute(sql.copy_manifest(deposit.ref.path, load_id, loaded_at, force=reloading))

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
                check.listed.name, check.listed.feed, done if ok else failed,
                "" if ok else "lignes chargées dans Snowflake différentes du manifeste",
                str(check.listed.row_count), str(got), check.listed.row_count, got,
                " | ".join(a.reason for a in check.alerts), deleted.get(check.listed.name),
            ))
        manifest_name = deposit.ref.path.rsplit("/", 1)[1]
        if loaded.get(manifest_name, 0) != 1:
            mismatch = True
            rows.append(LogRow(manifest_name, None, failed, "manifeste non chargé dans MANIFESTS", "1",
                               str(loaded.get(manifest_name, 0))))
        if mismatch:
            raise LoadMismatch([_cancelled_row(row, failed, reload_reason) for row in rows])
        if reloading:
            rows = [replace(row, reason=f"{reload_reason} ; lignes remplacées : {row.rows_deleted}") for row in rows]
        write_log(conn, load_id, run_date, deposit.ref, deposit.deposited_at_utc, rows)
        cur.execute("COMMIT")
        return rows
    except BaseException:
        cur.execute("ROLLBACK")
        raise


def _cancelled_row(row: LogRow, status: str, reload_reason: str | None) -> LogRow:
    """Ligne du journal d'un dépôt annulé : tous ses fichiers portent l'échec, même ceux au comptage juste.

    Le ROLLBACK a repris leurs lignes aussi. Une seule ligne LOADED ferait passer le manifeste pour
    traité : le dépôt ne serait jamais retenté, et la complétude verrait des flux qui n'existent pas.
    """
    reason = row.reason or "dépôt annulé à cause d'un autre fichier"
    if reload_reason is not None:
        reason = f"{reload_reason} ; {reason} ; annulé, anciennes lignes rétablies"
    return replace(row, status=status, reason=reason)
