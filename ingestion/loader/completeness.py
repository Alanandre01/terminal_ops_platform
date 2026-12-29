"""Complétude de `TOP_RAW` par terminal et par journée, telle qu'un run la voyait (décisions 21 à 23 du J7).

- Attendu : pour chaque terminal et chaque journée close, les flux de `contract.expected_feeds` (cinq
  flux, et le stock initial le 1er octobre). Les terminaux et les flux ne sont écrits que dans `contract`.
- Journée close au run D : toute journée jusqu'à D inclus, puisque ce run a lieu à l'heure limite de
  D (J+1, 4 h, heure de Paris). Une journée suivante n'est jamais signalée.
- Présent : au moins un fichier du flux `LOADED` ou `RELOADED`, quelle que soit la version. `REFUSED`
  et `FAILED` ne comptent pas, et `RELOAD_FAILED` ne retire rien.

`LOAD_LOG` garde le run qui a chargé chaque fichier : l'état se recalcule donc pour un run passé.
Ce module ne connaît pas Snowflake.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from . import contract, schedule
from .journal import FAILED, IN_PLACE, REFUSED

# Paliers de l'accord d'interface, section 7.
ALERT = "ALERTE"  # l'heure limite vient de passer
ESCALATION = "ESCALADE"  # l'heure d'escalade (J+1, 8 h) est passée aussi
EXPIRED = "HORS DÉLAI"  # J+7 passé : accord des deux équipes et retraitement manuel

History = list[tuple[str, date, str | None, str, date]]  # terminal, journée, flux, statut, premier run


class RunNotFound(RuntimeError):
    """`LOAD_LOG` ne va pas jusqu'à ce run : dire « incomplet » serait une affirmation sans preuve."""


@dataclass(frozen=True)
class Gap:
    terminal: str
    business_date: date
    missing: tuple[str, ...]
    expected: int
    level: str
    cause: str


def level_of(business_date: date, run_date: date) -> str:
    if not schedule.within_delivery_window(business_date, schedule.run_cutoff_utc(run_date)):
        return EXPIRED
    # Le run D a lieu à 4 h : pour D, seule l'heure limite est passée ; pour une journée antérieure,
    # 8 h du matin de son lendemain est passé depuis au moins 20 heures.
    return ALERT if business_date == run_date else ESCALATION


def gaps(history: History, run_date: date) -> list[Gap]:
    """Journées incomplètes au run `run_date`, dans l'ordre journée puis terminal."""
    if not history or max(run for *_, run in history) < run_date:
        raise RunNotFound(f"LOAD_LOG n'a aucune trace du run du {run_date} ni d'un run suivant : "
                          "run pas encore lancé, ou aucun dépôt reçu d'aucun terminal")
    seen = [row for row in history if row[4] <= run_date]
    present = {(terminal, day, feed) for terminal, day, feed, status, _ in seen if status in IN_PLACE}
    statuses: dict[tuple[str, date], set[str]] = {}
    for terminal, day, _, status, _ in seen:
        statuses.setdefault((terminal, day), set()).add(status)

    found = []
    for offset in range((run_date - contract.INITIAL_STOCK_DATE).days + 1):
        day = contract.INITIAL_STOCK_DATE + timedelta(days=offset)
        expected = contract.expected_feeds(day)
        for terminal in contract.TOS_OF_TERMINAL:
            missing = tuple(f for f in expected if (terminal, day, f) not in present)
            if missing:
                cause = _cause(statuses.get((terminal, day), set()))
                found.append(Gap(terminal, day, missing, len(expected), level_of(day, run_date), cause))
    return found


def _cause(statuses: set[str]) -> str:
    """Ce que le journal sait d'une journée incomplète : à qui s'adresser dépend de la réponse."""
    if FAILED in statuses:
        return "échec technique du chargement"
    if REFUSED in statuses:
        return "dépôt refusé, nouvelle version attendue"
    if statuses:
        return "dépôt partiel"
    return "aucun dépôt reçu"
