"""Déroulé d'un run (ADR 004) : quels manifestes traiter, contrôle, chargement ou refus, journal.

Ce module ne connaît ni S3 ni Snowflake : il reçoit un lecteur de `landing/` et un `Sink` qui
charge et journalise. Les tests lui donnent des faux ; `load_raw.py` lui donne les vrais.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Callable, Protocol

from . import schedule
from .checks import REFUSE, FileCheck, check_file
from .deposit import Deposit, ManifestError, ManifestRef, parse_manifest_path, read_deposit
from .journal import FAILED, LOADED, REFUSED, LoadMismatch, LogRow


class Sink(Protocol):
    def load(self, deposit: Deposit, checks: list[FileCheck]) -> list[LogRow]: ...

    def log(self, ref: ManifestRef, deposited_at: datetime | None, rows: list[LogRow]) -> None: ...


@dataclass
class Outcome:
    ref: ManifestRef
    status: str  # LOADED, REFUSED, FAILED, ou CHECKED en mode --dry-run
    rows: list[LogRow] = field(default_factory=list)


class RunStopped(RuntimeError):
    """Échec de la plateforme sur un dépôt : le run s'arrête, les dépôts suivants attendent."""

    def __init__(self, outcome: Outcome, cause: BaseException):
        super().__init__(f"échec du chargement de {outcome.ref.path} : {cause}")
        self.outcome = outcome
        self.cause = cause


def candidates(paths: list[str], processed: set[str], run_date: date) -> list[ManifestRef]:
    """Manifestes pas encore traités, d'une journée antérieure ou égale à celle du run, dans l'ordre :
    journée, terminal, version. L'heure de dépôt se vérifie après lecture du manifeste."""
    refs = [parse_manifest_path(p) for p in paths]
    kept = [r for r in refs if r and r.path not in processed and r.business_date <= run_date]
    return sorted(kept, key=lambda r: r.sort_key)


def refusal_rows(checks: list[FileCheck]) -> list[LogRow]:
    """Une ligne par fichier listé : son propre écart, ou le rappel du fichier qui fait refuser le dépôt."""
    culprits = [c.listed.name for c in checks if c.refused]
    rows = []
    for check in checks:
        refusals = [f for f in check.findings if f.level == REFUSE]
        alerts = " | ".join(a.reason for a in check.alerts)
        if refusals:
            first = refusals[0]
            rows.append(LogRow(check.listed.name, check.listed.feed, REFUSED,
                               " ; ".join(f.reason for f in refusals), first.expected, first.observed,
                               check.listed.row_count, 0, alerts))
        else:
            rows.append(LogRow(check.listed.name, check.listed.feed, REFUSED,
                               f"dépôt refusé à cause de : {', '.join(culprits)}", "", "",
                               check.listed.row_count, 0, alerts))
    return rows


def run_date(
    business_date: date,
    paths: list[str],
    processed: set[str],
    read: Callable[[str], bytes | None],
    sink: Sink | None,
) -> list[Outcome]:
    """Traite les manifestes visibles au run de la journée `business_date`.

    `sink` à None : contrôle seul (`--dry-run`), rien n'est chargé ni journalisé.
    `processed` est complété au fil du run.
    """
    outcomes: list[Outcome] = []
    for ref in candidates(paths, processed, business_date):
        raw = read(ref.path)
        try:
            if raw is None:
                raise ManifestError("manifeste disparu entre la liste et la lecture")
            deposit = read_deposit(ref, raw)
        except ManifestError as error:
            row = LogRow(ref.path.rsplit("/", 1)[1], None, REFUSED, error.reason, error.expected, error.observed)
            outcomes.append(_finish(sink, processed, Outcome(ref, REFUSED, [row]), None))
            continue

        if not schedule.is_visible(deposit.deposited_at_utc, business_date):
            continue  # déposé après l'heure du run : il sera vu par un run suivant

        if not schedule.within_delivery_window(ref.business_date, deposit.deposited_at_utc):
            observed = deposit.deposited_at_utc.astimezone(schedule.PARIS).date().isoformat()
            expected = schedule.last_delivery_date(ref.business_date).isoformat()
            rows = [LogRow(f.name, f.feed, REFUSED, "dépôt hors délai (après J+7, accord section 7)",
                           f"au plus tard le {expected}", observed, f.row_count, 0) for f in deposit.files]
            outcomes.append(_finish(sink, processed, Outcome(ref, REFUSED, rows), deposit.deposited_at_utc))
            continue

        checks = [check_file(ref.tos, f, read(f.path)) for f in deposit.files]
        if any(c.refused for c in checks):
            outcome = Outcome(ref, REFUSED, refusal_rows(checks))
            outcomes.append(_finish(sink, processed, outcome, deposit.deposited_at_utc))
            continue

        if sink is None:
            rows = [LogRow(c.listed.name, c.listed.feed, "CHECKED", rows_expected=c.listed.row_count,
                           alert=" | ".join(a.reason for a in c.alerts)) for c in checks]
            outcomes.append(Outcome(ref, "CHECKED", rows))
            continue
        try:
            rows = sink.load(deposit, checks)
        except LoadMismatch as error:
            outcome = Outcome(ref, FAILED, error.rows)
            sink.log(ref, deposit.deposited_at_utc, outcome.rows)
            raise RunStopped(outcome, error) from error
        except Exception as error:  # erreur Snowflake : tracée, puis le run s'arrête
            rows = [LogRow(c.listed.name, c.listed.feed, FAILED, "échec du COPY INTO, dépôt annulé",
                           "", str(error)[:1000], c.listed.row_count, 0) for c in checks]
            outcome = Outcome(ref, FAILED, rows)
            sink.log(ref, deposit.deposited_at_utc, rows)
            raise RunStopped(outcome, error) from error
        processed.add(ref.path)
        outcomes.append(Outcome(ref, LOADED, rows))
    return outcomes


def _finish(sink: Sink | None, processed: set[str], outcome: Outcome, deposited_at: datetime | None) -> Outcome:
    if sink is not None:
        sink.log(outcome.ref, deposited_at, outcome.rows)
        processed.add(outcome.ref.path)
    return outcome
