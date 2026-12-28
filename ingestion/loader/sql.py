"""Texte des requêtes du chargement : `COPY INTO`, comptage des lignes chargées, `query_tag`.

`COPY INTO` n'accepte pas de variables liées dans sa sous-requête : les valeurs (chemins, LOAD_ID,
heure de chargement) sont écrites dans le texte. Elles viennent toutes du chargeur lui-même ou de
noms déjà validés par `deposit.FILE_NAME`, et sont revérifiées ici avant d'être citées.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import date, datetime

from . import contract
from .journal import IN_PLACE, REFUSED
from .settings import LANDING_PREFIX

STAGE = "TOP_RAW.INGESTION.LANDING"
FILE_FORMAT = {
    "alpha": "TOP_RAW.INGESTION.ALPHA_CSV",
    "beta": "TOP_RAW.INGESTION.BETA_JSONL",
    "gamma": "TOP_RAW.INGESTION.GAMMA_CSV",
}
MANIFEST_FORMAT = "TOP_RAW.INGESTION.MANIFEST_JSON"
MANIFESTS_TABLE = "TOP_RAW.INGESTION.MANIFESTS"
LOAD_LOG_TABLE = "TOP_RAW.INGESTION.LOAD_LOG"

SAFE_PATH = re.compile(r"^tos=(alpha|beta|gamma)/terminal=T\d/date=\d{4}-\d{2}-\d{2}/[A-Za-z0-9_]+\.(csv|jsonl|json)$")


def quote_path(path: str) -> str:
    if not SAFE_PATH.match(path):
        raise ValueError(f"chemin refusé dans une requête : {path!r}")
    return f"'{path}'"


def quote_load_id(load_id: str) -> str:
    return f"'{uuid.UUID(load_id)}'"


def quote_timestamp(loaded_at: datetime) -> str:
    if loaded_at.tzinfo is None:
        raise ValueError("heure de chargement sans fuseau")
    return f"'{loaded_at.isoformat(timespec='milliseconds')}'::TIMESTAMP_TZ"


def _history(force: bool) -> str:
    """Conduite face à l'historique de chargement, que Snowflake garde 64 jours.

    Rechargement : `FORCE = TRUE`, car un DELETE n'efface pas l'historique et `COPY INTO` sauterait
    le fichier juste après la suppression de ses lignes.
    Chargement ordinaire : `LOAD_UNCERTAIN_FILES = TRUE`, pour charger un fichier dont le statut n'est
    plus connu (déposé depuis plus de 64 jours et jamais chargé). Un fichier connu comme chargé reste
    sauté ; au-delà de 64 jours, c'est LOAD_LOG qui empêche de le reprendre (`processed_manifests`).
    """
    return "\nFORCE = TRUE" if force else "\nLOAD_UNCERTAIN_FILES = TRUE"


def copy_file(tos: str, feed: str, path: str, load_id: str, loaded_at: datetime, force: bool = False) -> str:
    """Un `COPY INTO` pour un fichier listé, colonnes choisies par position (ADR 004).

    Pour Alpha et Gamma, `$n` lit la n-ième colonne du CSV ; une colonne connue ajoutée plus tard
    (`seal_number`) est lue à sa position, NULL pour un fichier qui ne l'a pas (à vérifier sur
    Snowflake au J6). Pour Beta, `$1` est l'objet JSON entier, chargé en VARIANT.
    """
    columns = contract.loaded_columns(tos, feed)
    if tos == "beta":
        values = ["$1"]
    else:
        values = [f"${i}" for i in range(1, len(columns) + 1)]
    values += ["METADATA$FILENAME", "METADATA$FILE_ROW_NUMBER", quote_timestamp(loaded_at), quote_load_id(load_id)]
    target = ", ".join(columns + contract.METADATA_COLUMNS)
    return (
        f"COPY INTO {contract.table_of(tos, feed)} ({target})\n"
        f"FROM (\n"
        f"    SELECT {', '.join(values)}\n"
        f"    FROM @{STAGE}\n"
        f")\n"
        f"FILES = ({quote_path(path)})\n"
        f"FILE_FORMAT = (FORMAT_NAME = '{FILE_FORMAT[tos]}')\n"
        f"ON_ERROR = ABORT_STATEMENT{_history(force)}"
    )


def copy_manifest(path: str, load_id: str, loaded_at: datetime, force: bool = False) -> str:
    values = ["$1", "METADATA$FILENAME", "METADATA$FILE_ROW_NUMBER", quote_timestamp(loaded_at), quote_load_id(load_id)]
    return (
        f"COPY INTO {MANIFESTS_TABLE} (RECORD, {', '.join(contract.METADATA_COLUMNS)})\n"
        f"FROM (\n"
        f"    SELECT {', '.join(values)}\n"
        f"    FROM @{STAGE}\n"
        f")\n"
        f"FILES = ({quote_path(path)})\n"
        f"FILE_FORMAT = (FORMAT_NAME = '{MANIFEST_FORMAT}')\n"
        f"ON_ERROR = ABORT_STATEMENT{_history(force)}"
    )


def quote_source_file(path: str) -> str:
    """Valeur de SOURCE_FILE pour un chemin relatif à `landing/` : METADATA$FILENAME part de la racine du bucket."""
    quote_path(path)
    return f"'{LANDING_PREFIX}{path}'"


def delete_file(table: str, path: str) -> str:
    """Retire les lignes d'un seul fichier, par son chemin complet et exact : jamais un motif, jamais une journée."""
    return f"DELETE FROM {table} WHERE SOURCE_FILE = {quote_source_file(path)}"


def file_state(table: str, columns: tuple[str, ...], path: str) -> str:
    """Nombre de lignes d'un fichier dans sa table, et deux empreintes indépendantes de l'ordre des lignes.

    DATA_HASH porte sur les données et leur numéro de ligne : un rechargement réussi ne la change pas.
    FULL_HASH porte en plus sur LOADED_AT et LOAD_ID : seul un ROLLBACK la laisse identique.
    """
    data = ", ".join(columns + ("SOURCE_FILE", "SOURCE_ROW_NUMBER"))
    return (
        f"SELECT COUNT(*) AS ROW_COUNT, HASH_AGG({data}) AS DATA_HASH, "
        f"HASH_AGG({data}, LOADED_AT, LOAD_ID) AS FULL_HASH\n"
        f"FROM {table}\n"
        f"WHERE SOURCE_FILE = {quote_source_file(path)}"
    )


def count_loaded(table: str, load_id: str) -> str:
    """Lignes chargées par l'exécution en cours, par nom de fichier.

    Le filtre sur LOAD_ID est volontaire : si `COPY INTO` sautait un fichier déjà chargé
    (historique de chargement), un comptage par fichier seul retrouverait les anciennes lignes
    et validerait un chargement qui n'a rien fait. Ici, il compterait zéro : écart, donc échec.
    Le nom est pris après le dernier `/`, quelle que soit la forme du chemin de METADATA$FILENAME.
    """
    return (
        f"SELECT REGEXP_SUBSTR(SOURCE_FILE, '[^/]+$') AS FILE_NAME, COUNT(*) AS ROWS_LOADED\n"
        f"FROM {table}\n"
        f"WHERE LOAD_ID = {quote_load_id(load_id)}\n"
        f"GROUP BY FILE_NAME"
    )


def query_tag(run_business_date: date, load_id: str, step: str = "load_raw") -> str:
    """Étiquette des requêtes du run : identifiants techniques seulement, jamais de chemin ni de variable d'environnement."""
    tag = {
        "app": "terminal_ops_platform",
        "step": step,
        "run_date": run_business_date.isoformat(),
        "load_id": str(uuid.UUID(load_id)),
    }
    return json.dumps(tag, separators=(",", ":"))


LOAD_LOG_COLUMNS = (
    "LOAD_ID", "RUN_BUSINESS_DATE", "MANIFEST_FILE", "TOS", "TERMINAL", "BUSINESS_DATE", "VERSION",
    "DEPOSITED_AT_UTC", "FILE_NAME", "FEED", "STATUS", "REASON", "EXPECTED", "OBSERVED",
    "ROWS_EXPECTED", "ROWS_LOADED", "ALERT",
)


def insert_load_log() -> str:
    placeholders = ", ".join(["%s"] * len(LOAD_LOG_COLUMNS))
    return f"INSERT INTO {LOAD_LOG_TABLE} ({', '.join(LOAD_LOG_COLUMNS)}) VALUES ({placeholders})"


def processed_manifests() -> str:
    """Manifestes déjà traités pour de bon : chargés, rechargés ou refusés. Un échec technique (FAILED) se
    rejoue ; un RELOAD_FAILED ne dit rien des données et n'est pas regardé ici."""
    statuses = ", ".join(f"'{s}'" for s in IN_PLACE + (REFUSED,))
    return f"SELECT DISTINCT MANIFEST_FILE FROM {LOAD_LOG_TABLE} WHERE STATUS IN ({statuses})"


def feed_history() -> str:
    """Premier run qui a donné chaque statut à chaque flux d'une journée, toutes versions confondues.

    FEED est vide quand le manifeste lui-même est en cause (illisible ou incohérent).
    """
    return (
        f"SELECT TERMINAL, BUSINESS_DATE, FEED, STATUS, MIN(RUN_BUSINESS_DATE)\n"
        f"FROM {LOAD_LOG_TABLE}\n"
        f"GROUP BY TERMINAL, BUSINESS_DATE, FEED, STATUS"
    )


def manifest_history() -> str:
    """Statuts connus d'un manifeste, avec le premier et le dernier run qui les ont écrits."""
    return (
        f"SELECT STATUS, MIN(RUN_BUSINESS_DATE), MAX(RUN_BUSINESS_DATE)\n"
        f"FROM {LOAD_LOG_TABLE}\n"
        f"WHERE MANIFEST_FILE = %s\n"
        f"GROUP BY STATUS"
    )
