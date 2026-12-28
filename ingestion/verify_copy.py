"""Vérifie sur Snowflake ce que le chargeur suppose de `COPY INTO` (J6, décisions 6, 8, 12 et 14).

1. Champs particuliers, avec les vrais file formats `ALPHA_CSV` et `GAMMA_CSV` et un `COPY INTO`
   à requête (`SELECT $1, $2 ...`), comme `load_raw` : champ vide, `""` quoté, texte `NULL`,
   texte `\\N`, barre oblique inverse dans un champ non quoté, accent (Gamma), ligne plus courte
   que l'en-tête (la position absente doit donner NULL).
2. Historique de chargement et transaction : `BEGIN`, `COPY`, `ROLLBACK` ; puis le même `COPY`
   sans `FORCE` dans une transaction validée ; puis le même `COPY` une troisième fois, qui doit
   charger 0 ligne (le comptage par LOAD_ID du chargeur repose sur ce saut). Le `COPY` porte
   `LOAD_UNCERTAIN_FILES = TRUE`, comme le chargement ordinaire.

Ne touche ni `landing/` ni les tables de `TOP_RAW` : les 3 fichiers de test vont dans le stage
personnel `@~` de `TOP_SERVICE`, sous un dossier propre à l'exécution, et les tables sont
`TEMPORARY` (supprimées par Snowflake à la fin de la session). À la fin, le script retire ses
3 fichiers par leur chemin exact (`REMOVE`), jamais par un motif.

Limite : les tables de test sont temporaires. Si Snowflake traitait l'historique de chargement
d'une table permanente autrement, le chargeur le verrait au premier dépôt FAILED retenté.

    python -m ingestion.verify_copy
"""

from __future__ import annotations

import json
import sys
import tempfile
import uuid
from pathlib import Path

from ingestion.loader import settings as settings_module
from ingestion.loader import warehouse

CASES = [
    ("empty_unquoted", ""),
    ("empty_quoted", '""'),
    ("null_text", "NULL"),
    ("backslash_n", "\\N"),
    ("backslash_text", "a\\b"),
    ("plain", "abc"),
]
FORMATS = {
    "ALPHA_CSV": (",", "utf-8", "alpha_cases.csv", []),
    "GAMMA_CSV": (";", "cp1252", "gamma_cases.csv", [("accent", "Défaut électrique")]),
}
ROLLBACK_FILE = "rollback.csv"
CASES_TABLE = "TOP_RAW.INGESTION.VERIFY_COPY_CASES"
ROLLBACK_TABLE = "TOP_RAW.INGESTION.VERIFY_COPY_ROLLBACK"


def write_files(directory: Path) -> list[Path]:
    paths = []
    for delimiter, encoding, name, extra in FORMATS.values():
        lines = [delimiter.join(["case", "value", "extra", "last"])]
        lines += [delimiter.join([case, value, "x", "y"]) for case, value in CASES + extra]
        lines.append(delimiter.join(["short_row", "v", "x"]))  # 3 champs pour un en-tête de 4
        path = directory / name
        path.write_bytes(("\n".join(lines) + "\n").encode(encoding))
        paths.append(path)
    path = directory / ROLLBACK_FILE
    path.write_bytes(b"a,b\n1,2\n3,4\n5,6\n")
    paths.append(path)
    return paths


def copy_status(cur) -> str:
    rows = cur.fetchall()
    if rows and len(rows[0]) >= 4:
        return "; ".join(f"{r[0].rsplit('/', 1)[-1]} {r[1]}, {r[3]} ligne(s) chargée(s)" for r in rows)
    return "; ".join(str(r[0]) for r in rows) or "(pas de résultat)"


def count(cur, table: str) -> int:
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    return cur.fetchone()[0]


def main() -> int:
    try:
        conf = settings_module.load()
    except settings_module.SettingsError as error:
        print(f"Configuration : {error}", file=sys.stderr)
        return 2

    run_id = str(uuid.uuid4())
    folder = f"@~/verify_copy/{run_id}"
    tag = json.dumps({"app": "terminal_ops_platform", "step": "verify_copy", "run_id": run_id}, separators=(",", ":"))
    conn = warehouse.connect(conf, tag)
    cur = conn.cursor()
    names: list[str] = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for path in write_files(Path(tmp)):
                cur.execute(f"PUT 'file://{path.as_posix()}' {folder}/ AUTO_COMPRESS = FALSE OVERWRITE = FALSE")
                names.append(path.name)
        print(f"Fichiers de test déposés dans {folder}/ : {', '.join(names)}")

        # 1. Champs particuliers
        cur.execute(f"CREATE TEMPORARY TABLE {CASES_TABLE} (FMT VARCHAR, CASE_NAME VARCHAR, VALUE VARCHAR, "
                    f"LAST VARCHAR, ROW_NUMBER NUMBER, FILE_NAME VARCHAR)")
        for fmt, (_, _, name, _) in FORMATS.items():
            cur.execute(
                f"COPY INTO {CASES_TABLE} (FMT, CASE_NAME, VALUE, LAST, ROW_NUMBER, FILE_NAME)\n"
                f"FROM (SELECT '{fmt}', $1, $2, $4, METADATA$FILE_ROW_NUMBER, METADATA$FILENAME FROM {folder}/)\n"
                f"FILES = ('{name}')\n"
                f"FILE_FORMAT = (FORMAT_NAME = 'TOP_RAW.INGESTION.{fmt}')\n"
                f"ON_ERROR = ABORT_STATEMENT"
            )
            print(f"COPY {fmt} : {copy_status(cur)}")
        cur.execute(f"SELECT FMT, CASE_NAME, VALUE IS NULL, VALUE = '', VALUE, LAST IS NULL, ROW_NUMBER "
                    f"FROM {CASES_TABLE} ORDER BY FMT, ROW_NUMBER")
        print("\nformat     cas              VALUE IS NULL  VALUE = ''  VALUE lue      LAST IS NULL  ligne")
        for fmt, case, is_null, is_empty, value, last_null, row in cur.fetchall():
            shown = "NULL" if value is None else repr(value)
            print(f"{fmt:<10} {case:<16} {str(is_null):<14} {str(is_empty):<11} {shown:<14} {str(last_null):<13} {row}")
        cur.execute(f"SELECT DISTINCT FILE_NAME FROM {CASES_TABLE}")
        print("METADATA$FILENAME dans @~ :", ", ".join(r[0] for r in cur.fetchall()))

        # 2. Historique de chargement et transaction
        print()
        cur.execute(f"CREATE TEMPORARY TABLE {ROLLBACK_TABLE} (A VARCHAR, B VARCHAR)")
        copy = (f"COPY INTO {ROLLBACK_TABLE} (A, B) FROM (SELECT $1, $2 FROM {folder}/) FILES = ('{ROLLBACK_FILE}') "
                f"FILE_FORMAT = (FORMAT_NAME = 'TOP_RAW.INGESTION.ALPHA_CSV') ON_ERROR = ABORT_STATEMENT "
                f"LOAD_UNCERTAIN_FILES = TRUE")
        cur.execute("BEGIN")
        cur.execute(copy)
        status = copy_status(cur)
        inside = count(cur, ROLLBACK_TABLE)
        cur.execute("ROLLBACK")
        after_rollback = count(cur, ROLLBACK_TABLE)
        print(f"a. BEGIN, COPY ({status}), {inside} ligne(s) dans la transaction, ROLLBACK : {after_rollback} ligne(s)")

        cur.execute("BEGIN")
        cur.execute(copy)
        status = copy_status(cur)
        cur.execute("COMMIT")
        second = count(cur, ROLLBACK_TABLE)
        print(f"b. Même COPY sans FORCE après le ROLLBACK, puis COMMIT ({status}) : {second} ligne(s)")

        cur.execute(copy)
        status = copy_status(cur)
        third = count(cur, ROLLBACK_TABLE)
        print(f"c. Même COPY une troisième fois ({status}) : {third} ligne(s)")

        print()
        print("Rechargement après ROLLBACK :", "OUI" if second == 3 else f"NON ({second} ligne(s) au lieu de 3)")
        print("Fichier déjà chargé sauté :", "OUI" if third == second else f"NON ({third - second} ligne(s) ajoutée(s))")
        return 0
    finally:
        try:
            for name in names:
                cur.execute(f"REMOVE {folder}/{name}")
            cur.execute(f"LIST {folder}/")
            left = cur.fetchall()
            print(f"Nettoyage de {folder}/ : {len(names)} fichier(s) retiré(s), {len(left)} restant(s)")
        finally:
            conn.close()


if __name__ == "__main__":
    sys.exit(main())
