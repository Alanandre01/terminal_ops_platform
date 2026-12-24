"""Charge les dépôts de `landing/` dans `TOP_RAW`, un run simulé par journée (story 7, ADR 004).

`--run-date D` désigne la journée d'exploitation D, pas le jour du run : le run de D a lieu
le lendemain, J+1 à 4 h, heure de Paris (heure limite de l'accord d'interface). Il traite tous les
manifestes déposés jusque-là et pas encore traités, y compris les dépôts tardifs et rectificatifs
des journées précédentes. `run_day.py --date` aura le même sens.

Exemples (depuis la racine du repo, venv activé, `.env` du poste avec TOP_SERVICE et TOP_LOADER) :

    python -m ingestion.load_raw --run-date 2026-10-05 --dry-run
    python -m ingestion.load_raw --from 2026-10-01 --to 2026-10-30

`--reload MANIFESTE --reason "..."` recharge un dépôt déjà chargé ou en échec technique : ses lignes
sont supprimées puis rechargées dans une même transaction. Avec `--dry-run`, contrôle S3 seul.
"""

from __future__ import annotations

import argparse
import sys
import uuid
from datetime import UTC, date, datetime, timedelta

from ingestion.loader import settings as settings_module
from ingestion.loader import reload as reload_module
from ingestion.loader import sql, warehouse
from ingestion.loader.journal import LogRow
from ingestion.loader.landing import Landing
from ingestion.loader.run import Outcome, RunStopped, run_date
from ingestion.loader.schedule import run_cutoff_utc


class SnowflakeSink:
    def __init__(self, conn, load_id: str, loaded_at: datetime, business_date: date, reload_reason: str | None = None):
        self.conn, self.load_id, self.loaded_at, self.business_date = conn, load_id, loaded_at, business_date
        self.reload_reason = reload_reason

    def load(self, deposit, checks) -> list[LogRow]:
        return warehouse.load_deposit(self.conn, deposit, checks, self.load_id, self.loaded_at, self.business_date,
                                      self.reload_reason)

    def log(self, ref, deposited_at, rows) -> None:
        warehouse.write_log(self.conn, self.load_id, self.business_date, ref, deposited_at, rows)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m ingestion.load_raw",
        description="Charge les dépôts de landing/ dans TOP_RAW. Une date désigne la journée "
                    "d'exploitation D ; son run simulé a lieu le lendemain à 4 h, heure de Paris.",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--run-date", type=date.fromisoformat, help="journée D à traiter (run à D+1, 4 h, Paris)")
    group.add_argument("--from", dest="date_from", type=date.fromisoformat, help="première journée d'une série")
    group.add_argument("--reload", metavar="MANIFESTE",
                       help="recharge un seul dépôt : chemin de son manifeste, relatif à landing/ (demande --reason)")
    parser.add_argument("--reason", help="motif du rechargement, écrit dans LOAD_LOG (avec --reload)")
    parser.add_argument("--to", dest="date_to", type=date.fromisoformat, help="dernière journée de la série (avec --from)")
    parser.add_argument("--dry-run", action="store_true", help="contrôle seul, sans Snowflake : rien n'est chargé ni journalisé")
    args = parser.parse_args(argv)
    if args.date_from and not args.date_to:
        parser.error("--from demande --to")
    if args.date_to and not args.date_from:
        parser.error("--to demande --from")
    if args.date_from and args.date_to < args.date_from:
        parser.error("--to est antérieur à --from")
    if args.reload and not args.reason:
        parser.error("--reload demande --reason")
    if args.reason and not args.reload:
        parser.error("--reason demande --reload")
    return args


def business_dates(args: argparse.Namespace) -> list[date]:
    if args.run_date:
        return [args.run_date]
    days = (args.date_to - args.date_from).days
    return [args.date_from + timedelta(days=i) for i in range(days + 1)]


def report(day: date, outcomes: list[Outcome]) -> None:
    print(f"Journée {day} (run simulé à {run_cutoff_utc(day):%Y-%m-%d %H:%M} UTC) : {len(outcomes)} dépôt(s)")
    for outcome in outcomes:
        rows = sum(r.rows_loaded or 0 for r in outcome.rows)
        print(f"  {outcome.status:<8} {outcome.ref.path}" + (f"  {rows} lignes" if outcome.status == "LOADED" else ""))
        for row in outcome.rows:
            if row.status in ("REFUSED", "FAILED"):
                detail = f" (attendu {row.expected}, observé {row.observed})" if row.expected or row.observed else ""
                print(f"           {row.file_name} : {row.reason}{detail}")
            if row.alert:
                print(f"           ALERTE {row.file_name} : {row.alert}")


def reload_report(outcome: Outcome) -> None:
    print(f"{outcome.status} {outcome.ref.path}")
    for row in outcome.rows:
        print(f"  {row.file_name} : {row.rows_deleted} ligne(s) supprimée(s), {row.rows_loaded} rechargée(s)")


def reload_deposit(args: argparse.Namespace, conf, landing: Landing) -> int:
    """`--reload` : contrôle d'abord, puis remplacement, puis comparaison avec l'état d'avant."""
    conn = None
    try:
        reason = reload_module.clean_reason(args.reason)
        plan = reload_module.prepare(args.reload, landing.read)
        if args.dry_run:
            total = sum(c.listed.row_count for c in plan.checks)
            print(f"CHECKED  {args.reload} : {len(plan.checks)} fichier(s) conforme(s), {total} lignes attendues. "
                  f"Rien n'est supprimé ni rechargé ; LOAD_LOG n'est pas consulté.")
            return 0
        load_id = str(uuid.uuid4())
        conn = warehouse.connect(conf, sql.query_tag(plan.deposit.ref.business_date, load_id, "reload"))
        run_day = reload_module.original_run_date(warehouse.manifest_history(conn, args.reload))
        sink = SnowflakeSink(conn, load_id, datetime.now(UTC), run_day, reason)
        before = warehouse.deposit_state(conn, plan.deposit)
        outcome = reload_module.execute(plan, reason, sink)
        reload_report(outcome)
        after = warehouse.deposit_state(conn, plan.deposit)
        if not any(state.rows for state in before.values()):
            print("Dépôt absent de TOP_RAW avant ce chargement : rien à comparer")
            return 0
        same_rows = all(after[name].rows == before[name].rows for name in before)
        same_data = all(after[name].data_hash == before[name].data_hash for name in before)
        print(f"Compteurs identiques à l'état d'avant : {'OUI' if same_rows else 'NON'}")
        print(f"Contenu identique à l'état d'avant : {'OUI' if same_data else 'NON'}")
        return 0
    except reload_module.ReloadDenied as denied:
        print(f"Rechargement refusé, rien n'a changé : {denied}", file=sys.stderr)
        return 2
    except RunStopped as stop:
        print(f"{stop.outcome.status} : {stop}. Anciennes lignes conservées, trace dans LOAD_LOG.", file=sys.stderr)
        return 1
    finally:
        if conn is not None:
            conn.close()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        conf = settings_module.load(need_snowflake=not args.dry_run)
    except settings_module.SettingsError as error:
        print(f"Configuration : {error}", file=sys.stderr)
        return 2

    landing = Landing(conf)
    if args.reload:
        return reload_deposit(args, conf, landing)

    days = business_dates(args)
    paths = landing.list_paths()

    if args.dry_run:
        processed: set[str] = set()
        for day in days:
            outcomes = run_date(day, paths, processed, landing.read, None)
            processed.update(o.ref.path for o in outcomes)
            report(day, outcomes)
        return 0

    first_load_id = str(uuid.uuid4())
    conn = warehouse.connect(conf, sql.query_tag(days[0], first_load_id))
    try:
        print("Objets d'ingestion :", ", ".join(warehouse.apply_ddl(conn)))
        processed = warehouse.processed_manifests(conn)
        for index, day in enumerate(days):
            load_id = first_load_id if index == 0 else str(uuid.uuid4())
            warehouse.set_query_tag(conn, sql.query_tag(day, load_id))
            sink = SnowflakeSink(conn, load_id, datetime.now(UTC), day)
            try:
                outcomes = run_date(day, paths, processed, landing.read, sink)
            except RunStopped as stop:
                report(day, [stop.outcome])
                print(f"Run arrêté : {stop}", file=sys.stderr)
                return 1
            report(day, outcomes)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
