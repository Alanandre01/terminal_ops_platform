"""Rechargement explicite d'un dépôt, désigné par son manifeste (ADR 004, décisions 16 à 19 du J7).

Deux temps, séparés exprès :

1. `prepare` décide si le rechargement est permis et recontrôle les fichiers dans S3. Tant qu'il n'a
   pas réussi, aucune ligne n'est supprimée.
2. `execute` remplace les lignes (une transaction, dans `warehouse.load_deposit`). En cas d'échec, la
   trace RELOAD_FAILED est écrite après le ROLLBACK, hors de la transaction annulée.

Comme `run.py`, ce module ne connaît ni S3 ni Snowflake.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Callable

from .checks import REFUSE, FileCheck, check_file
from .deposit import Deposit, ManifestError, parse_manifest_path, read_deposit
from .journal import FAILED, IN_PLACE, RELOAD_FAILED, RELOADED, LoadMismatch, LogRow
from .run import Outcome, RunStopped, Sink

MAX_REASON = 300


class ReloadDenied(RuntimeError):
    """Rechargement refusé avant toute écriture dans Snowflake : rien n'a changé."""


@dataclass(frozen=True)
class Reload:
    deposit: Deposit
    checks: list[FileCheck]


def clean_reason(text: str) -> str:
    """Motif sur une ligne, obligatoire : `LOAD_LOG` doit dire pourquoi des lignes ont été remplacées."""
    reason = " ".join(text.split())
    if not reason:
        raise ReloadDenied("motif vide (--reason)")
    if len(reason) > MAX_REASON:
        raise ReloadDenied(f"motif trop long : {len(reason)} caractères, {MAX_REASON} au plus")
    return reason


def original_run_date(history: list[tuple[str, date, date]]) -> date:
    """Journée de run à garder dans le journal, ou `ReloadDenied` si ce dépôt ne se recharge pas.

    Dépôt en place : le run qui l'a chargé la première fois. Dépôt en échec technique : son dernier
    run en échec. Le rechargement ne se fait ainsi jamais passer pour une livraison plus tardive.
    Un RELOAD_FAILED ne compte pas : il ne dit rien de la présence des données.
    """
    loaded = [first for status, first, _ in history if status in IN_PLACE]
    if loaded:
        return min(loaded)
    failed = [last for status, _, last in history if status == FAILED]
    if failed:
        return max(failed)
    if history:
        raise ReloadDenied("dépôt refusé : il faut une nouvelle version, pas un rechargement")
    raise ReloadDenied("dépôt jamais traité : utilise --run-date")


def prepare(manifest_path: str, read: Callable[[str], bytes | None]) -> Reload:
    """Relit le manifeste et recontrôle tous ses fichiers dans S3. Un seul écart arrête tout."""
    ref = parse_manifest_path(manifest_path)
    if ref is None:
        raise ReloadDenied("chemin de manifeste non reconnu (attendu : relatif à landing/, "
                           "tos=<tos>/terminal=<T>/date=<AAAA-MM-JJ>/<T>_manifest_<AAAAMMJJ>_v<NN>.json)")
    raw = read(ref.path)
    if raw is None:
        raise ReloadDenied("manifeste absent de landing/")
    try:
        deposit = read_deposit(ref, raw)
    except ManifestError as error:
        raise ReloadDenied(f"manifeste non conforme : {error.reason}") from error
    checks = [check_file(ref.tos, f, read(f.path)) for f in deposit.files]
    problems = [f"{f.file_name} : {f.reason}" for c in checks for f in c.findings if f.level == REFUSE]
    if problems:
        raise ReloadDenied("fichiers non conformes dans landing/, rien n'est supprimé : " + " ; ".join(problems))
    return Reload(deposit, checks)


def execute(plan: Reload, reason: str, sink: Sink) -> Outcome:
    """Remplace les lignes du dépôt. Lève `RunStopped` en cas d'échec, une fois la trace écrite."""
    ref, deposited_at = plan.deposit.ref, plan.deposit.deposited_at_utc
    try:
        return Outcome(ref, RELOADED, sink.load(plan.deposit, plan.checks))
    except LoadMismatch as error:
        cause, rows = error, error.rows
    except Exception as error:  # erreur Snowflake pendant le DELETE ou un COPY INTO
        cause = error
        rows = [LogRow(c.listed.name, c.listed.feed, RELOAD_FAILED,
                       f"{reason} ; erreur Snowflake ; annulé, état d'avant inchangé",
                       "", str(error)[:1000], c.listed.row_count, 0) for c in plan.checks]
    outcome = Outcome(ref, RELOAD_FAILED, rows)
    sink.log(ref, deposited_at, rows)
    raise RunStopped(outcome, cause) from cause
