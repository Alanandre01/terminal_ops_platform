"""Vérifie sur les vraies tables qu'un rechargement qui échoue laisse les anciennes lignes en place (J7, décision 19).

Le script prend un dépôt déjà chargé et lance le vrai rechargement (`reload.execute`), après avoir
faussé en mémoire le nombre de lignes attendu d'un seul fichier (+1). L'échec arrive donc au pire
moment : les anciennes lignes sont supprimées, les fichiers rechargés, et le comptage ne tombe pas
juste. Le chargeur doit alors faire un ROLLBACK, puis écrire RELOAD_FAILED.

Le script compare l'état du dépôt avant et après, fichier par fichier : nombre de lignes, empreinte
des données, empreinte complète avec LOADED_AT et LOAD_ID. La troisième est la preuve du ROLLBACK :
des lignes rechargées auraient un autre LOAD_ID.

Rien n'est modifié dans `landing/`. Le script n'ouvre aucune transaction et n'exécute aucun DDL.
Il laisse une trace voulue dans LOAD_LOG : une ligne RELOAD_FAILED par fichier du dépôt.
Il contient un DELETE (annulé) dans TOP_RAW : à lancer seulement avec un accord explicite.

    python -m ingestion.verify_reload
"""

from __future__ import annotations

import argparse
import sys
import uuid
from dataclasses import replace
from datetime import UTC, datetime

from ingestion.load_raw import SnowflakeSink
from ingestion.loader import reload as reload_module
from ingestion.loader import settings as settings_module
from ingestion.loader import sql, warehouse
from ingestion.loader.journal import IN_PLACE, RELOAD_FAILED, LoadMismatch
from ingestion.loader.landing import Landing
from ingestion.loader.run import RunStopped

DEFAULT_MANIFEST = "tos=gamma/terminal=T4/date=2026-10-16/T4_manifest_20261016_v01.json"
REASON = "verify_reload : échec provoqué pour le test"


def falsify(plan: reload_module.Reload) -> reload_module.Reload:
    """Le même dépôt, avec une ligne de trop attendue dans son premier fichier. En mémoire seulement."""
    first = plan.checks[0]
    wrong = replace(first, listed=replace(first.listed, row_count=first.listed.row_count + 1))
    return replace(plan, checks=[wrong, *plan.checks[1:]])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ingestion.verify_reload",
                                     description="Provoque l'échec d'un rechargement et vérifie que rien n'a changé.")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST, help="dépôt déjà chargé (défaut : T4 du 16 octobre, v01)")
    args = parser.parse_args(argv)

    conn = None
    try:
        conf = settings_module.load()
        plan = reload_module.prepare(args.manifest, Landing(conf).read)
        load_id = str(uuid.uuid4())
        conn = warehouse.connect(conf, sql.query_tag(plan.deposit.ref.business_date, load_id, "verify_reload"))
        history = warehouse.manifest_history(conn, args.manifest)
        if not any(status in IN_PLACE for status, _, _ in history):
            raise reload_module.ReloadDenied("ce dépôt n'est pas en place dans TOP_RAW : le test ne prouverait rien")
        before = warehouse.deposit_state(conn, plan.deposit)
        sink = SnowflakeSink(conn, load_id, datetime.now(UTC), reload_module.original_run_date(history), REASON)
        try:
            reload_module.execute(falsify(plan), REASON, sink)
        except RunStopped as stop:
            failure = stop
        else:
            print("ÉCHEC DU TEST : le rechargement faussé a été validé", file=sys.stderr)
            return 1
        after = warehouse.deposit_state(conn, plan.deposit)
        cur = conn.cursor()
        cur.execute(f"SELECT COUNT(*) FROM {sql.LOAD_LOG_TABLE} WHERE LOAD_ID = %s AND STATUS = %s", (load_id, RELOAD_FAILED))
        logged = cur.fetchone()[0]
        still_processed = args.manifest in warehouse.processed_manifests(conn)
    except settings_module.SettingsError as error:
        print(f"Configuration : {error}", file=sys.stderr)
        return 2
    except reload_module.ReloadDenied as denied:
        print(f"Test impossible, rien n'a changé : {denied}", file=sys.stderr)
        return 2
    finally:
        if conn is not None:
            conn.close()

    rows = failure.outcome.rows
    print(f"Dépôt : {args.manifest}")
    print(f"Échec obtenu : {failure.cause}")
    for row in rows:
        print(f"  {row.file_name} : {row.rows_deleted} supprimée(s), {row.rows_loaded} rechargée(s), "
              f"{row.rows_expected} attendue(s), puis annulé")
    print("\nfichier                                   lignes avant  après   données     LOADED_AT et LOAD_ID")
    for name, old in before.items():
        now = after[name]
        print(f"{name:<41} {old.rows:>12} {now.rows:>6}   {'identiques' if now.data_hash == old.data_hash else 'DIFFÉRENTES'}  "
              f"{'identiques' if now.full_hash == old.full_hash else 'DIFFÉRENTS'}")

    results = {
        # Sans ces deux points, un échec survenu trop tôt passerait pour un ROLLBACK réussi.
        "Échec après le DELETE et les COPY INTO": isinstance(failure.cause, LoadMismatch)
        and all(r.rows_deleted == before[r.file_name].rows and r.rows_loaded == before[r.file_name].rows for r in rows),
        "Dépôt non vide avant le test": sum(state.rows for state in before.values()) > 1,
        "État identique après le ROLLBACK": before == after,
        "Trace RELOAD_FAILED écrite pour chaque fichier": logged == len(plan.checks),
        "Dépôt toujours considéré comme chargé": still_processed,
    }
    print()
    for label, ok in results.items():
        print(f"{'OK ' if ok else 'NON'} {label}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
