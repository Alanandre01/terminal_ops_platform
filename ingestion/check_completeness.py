"""Contrôle de complétude : chaque terminal a-t-il livré tous ses flux pour chaque journée close ?

`--run-date D` a le même sens que pour `load_raw` : l'état après le run de la journée D (J+1, 4 h, heure
de Paris). Le contrôle lit `LOAD_LOG`, n'écrit rien, et peut recalculer l'état d'un run passé.

    python -m ingestion.check_completeness --run-date 2026-10-14
    python -m ingestion.check_completeness --from 2026-10-01 --to 2026-10-30

Codes de sortie : 0 complet ; 2 contrôle impossible (configuration, ou run absent de LOAD_LOG) ;
3 au moins une journée incomplète. Une erreur Snowflake non prévue sort en 1. Le contrôle alerte et ne
décide de rien : ce que la plateforme publie quand un terminal manque appartient à l'ADR 009.
"""

from __future__ import annotations

import argparse
import sys
import uuid
from datetime import date

from ingestion.load_raw import business_dates
from ingestion.loader import contract, schedule, sql, warehouse
from ingestion.loader import settings as settings_module
from ingestion.loader.completeness import EXPIRED, Gap, RunNotFound, gaps

INCOMPLETE = 3


def describe(gap: Gap) -> str:
    deadline = schedule.run_cutoff_utc(gap.business_date).astimezone(schedule.PARIS)
    last_day = schedule.last_delivery_date(gap.business_date)
    window = (f"délai dépassé depuis le {last_day}, retraitement manuel" if gap.level == EXPIRED
              else f"dépôt accepté jusqu'au {last_day} inclus")
    missing = "tous les flux" if len(gap.missing) == gap.expected else ", ".join(gap.missing)
    return (f"  {gap.level:<10} {gap.terminal} {gap.business_date} : manque {missing} ({gap.cause}) ; "
            f"attendu le {deadline:%Y-%m-%d à %H:%M}, {window}")


def report(run_date: date, found: list[Gap]) -> None:
    at = schedule.run_cutoff_utc(run_date).astimezone(schedule.PARIS)
    days = (run_date - contract.INITIAL_STOCK_DATE).days + 1
    scope = f"{days} journée(s) close(s), {len(contract.TOS_OF_TERMINAL)} terminaux"
    state = f"INCOMPLET, {len(found)} journée(s) en manque" if found else "complet"
    print(f"Run du {run_date} ({at:%Y-%m-%d %H:%M}, Paris) : {state} ({scope})")
    for gap in found:
        print(describe(gap))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m ingestion.check_completeness",
                                     description="Signale les flux manquants par terminal et par journée close.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--run-date", type=date.fromisoformat, help="état après le run de la journée D")
    group.add_argument("--from", dest="date_from", type=date.fromisoformat, help="premier run d'une série")
    parser.add_argument("--to", dest="date_to", type=date.fromisoformat, help="dernier run de la série (avec --from)")
    args = parser.parse_args(argv)
    if bool(args.date_from) != bool(args.date_to):
        parser.error("--from et --to vont ensemble")
    if args.date_from and args.date_to < args.date_from:
        parser.error("--to est antérieur à --from")
    first = args.run_date or args.date_from
    if first < contract.INITIAL_STOCK_DATE:
        parser.error(f"première journée attendue : {contract.INITIAL_STOCK_DATE}")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    days = business_dates(args)
    try:
        conf = settings_module.load()
    except settings_module.SettingsError as error:
        print(f"Configuration : {error}", file=sys.stderr)
        return 2
    conn = warehouse.connect(conf, sql.query_tag(days[-1], str(uuid.uuid4()), "check_completeness"))
    try:
        history = warehouse.feed_history(conn)
    finally:
        conn.close()

    incomplete = False
    for day in days:
        try:
            found = gaps(history, day)
        except RunNotFound as error:
            print(f"Contrôle impossible : {error}", file=sys.stderr)
            return 2
        report(day, found)
        incomplete |= bool(found)
    return INCOMPLETE if incomplete else 0


if __name__ == "__main__":
    sys.exit(main())
