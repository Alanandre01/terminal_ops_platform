"""Interface du module generator/legacy_quirks/ (SPEC.md, section 9).

Ce fichier est le contrat entre le générateur et le module qui simule l'ancien reporting.
Le module est écrit à part et n'est pas relu avant le Sprint 5 ; ce fichier ne contient aucune
règle de calcul de l'ancien reporting.

Le module doit exposer :

    def build_extracts(world: TerminalWorld, context: LegacyContext) -> ExtractOutput

- `world` : l'état vrai d'un terminal sur la période, corrigé, avant les anomalies de fichier
  (doublons, chiffres de contrôle faux, versions, rectificatifs) et avant la mise au format du
  TOS. Les valeurs inconnues à la fin de la période (départ après le 30 novembre, par exemple)
  valent None.
- `context.rng` : le seul aléa autorisé, une instance `random.Random` dérivée du --seed, du
  terminal et de l'étiquette "legacy". Le module n'utilise ni le module `random` global, ni
  l'heure réelle, ni l'ordre d'itération d'un `set` : à --seed égal, la sortie est identique.
- La sortie associe à chaque couple (date du rapport, nom de l'extrait) la liste de ses lignes.
  Une ligne est un tuple dans l'ordre des colonnes de EXTRACTS, aux types indiqués. La date du
  rapport est celle du dossier où le fichier est écrit ; elle doit tomber dans la période. Un
  couple absent donne un fichier avec l'en-tête seul.

Le générateur vérifie la sortie avec validate_extracts(), puis écrit lui-même les fichiers au
format commun (legacy_output.py) : UTF-8, `;`, virgule décimale, `JJ/MM/AAAA HH:MM` en heure de
Paris, `JJ/MM/AAAA` pour les dates.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Callable

INTERFACE_VERSION = 1
MODULE_NAME = "legacy_quirks"
ENTRY_POINT = "build_extracts"


# ---------------------------------------------------------------- entrée du module
@dataclass(frozen=True)
class LegacyContainer:
    number: str  # forme canonique ISO 6346, 11 caractères (OSTU1234563)
    iso_type: str  # code taille-type (45G1)
    teu: Decimal  # 1, 2 ou 2.25
    weight_kg: int


@dataclass(frozen=True)
class LegacyMove:
    source_id: str  # identifiant du TOS de la ligne qui porte la vérité
    category: str  # LOAD, DISCHARGE, RESTOW, YARD_SHIFT, GATE_IN, GATE_OUT
    origin: str  # VESSEL, YARD, GATE
    destination: str
    status: str  # PLANNED, IN_PROGRESS, DONE, CANCELLED, à la fin de la période
    container: LegacyContainer | None
    equipment_code: str | None  # code du TOS : portique pour le quai, cavalier sinon
    call_code: str | None  # numéro d'escale du TOS, None hors quai
    started_at: datetime | None  # UTC, avec fuseau
    ended_at: datetime | None
    cancelled_at: datetime | None


@dataclass(frozen=True)
class LegacyVesselCall:
    call_code: str
    imo: str
    vessel_name: str
    voyage: str
    eta: datetime
    ata: datetime | None
    berthed_at: datetime | None
    departed_at: datetime | None


@dataclass(frozen=True)
class LegacyEquipment:
    code: str
    kind: str  # QC (portique) ou SC (cavalier)
    in_service_since: date
    models: tuple[tuple[date | None, str], ...]  # (à partir du, modèle)
    listed_from: date | None  # premier jour dans la liste du TOS, None = avant la période
    listed_until: date | None  # premier jour hors de la liste, None = jamais retiré


@dataclass(frozen=True)
class LegacyDowntime:
    source_id: str
    equipment_code: str
    kind: str  # BREAKDOWN ou MAINTENANCE
    started_at: datetime
    ended_at: datetime | None
    reason: str  # libellé du TOS


@dataclass(frozen=True)
class LegacyStockItem:
    container: LegacyContainer
    in_yard_since: datetime


@dataclass(frozen=True)
class LegacyYardDay:
    business_date: date
    container_count: int
    teu: Decimal  # 2 décimales


@dataclass(frozen=True)
class TerminalWorld:
    terminal: str  # T1 à T4
    tos: str  # alpha, beta, gamma
    capacity_teu: int
    period_first: date
    period_last: date
    timezone: str  # Europe/Paris
    moves: tuple[LegacyMove, ...]
    vessel_calls: tuple[LegacyVesselCall, ...]
    equipment: tuple[LegacyEquipment, ...]
    downtimes: tuple[LegacyDowntime, ...]
    initial_stock: tuple[LegacyStockItem, ...]  # en parc le 1er octobre à 0 h
    yard_end_of_day: tuple[LegacyYardDay, ...]  # stock vrai en fin de journée


@dataclass(frozen=True)
class LegacyContext:
    seed: int
    terminal: str
    rng: random.Random


ExtractOutput = dict[tuple[date, str], list[tuple]]
Builder = Callable[[TerminalWorld, LegacyContext], ExtractOutput]


# ---------------------------------------------------------------- sortie du module
@dataclass(frozen=True)
class Column:
    name: str
    kind: str  # terminal, date, datetime, int, decimal, text, choice
    decimals: int | None = None
    choices: tuple[str, ...] | None = None
    minimum: Decimal | None = None
    maximum: Decimal | None = None


CATEGORIES = ("Chargement", "Déchargement", "Restow", "Transfert parc", "Entrée porte", "Sortie porte")
EQUIPMENT_TYPES = ("Portique", "Cavalier")
_PCT = dict(decimals=1, minimum=Decimal("0"), maximum=Decimal("100"))
_HOURS = dict(decimals=2, minimum=Decimal("0"))

EXTRACTS: dict[str, tuple[Column, ...]] = {
    "moves_daily": (
        Column("terminal", "terminal"), Column("date_exploitation", "date"),
        Column("categorie", "choice", choices=CATEGORIES), Column("nb_mouvements", "int"),
    ),
    "qc_productivity": (
        Column("terminal", "terminal"), Column("date_exploitation", "date"), Column("escale", "text"),
        Column("portique", "text"), Column("nb_mouvements", "int"), Column("heures_travail", "decimal", **_HOURS),
        Column("mvts_par_heure", "decimal", decimals=2, minimum=Decimal("0")),
    ),
    "berth_time": (
        Column("terminal", "terminal"), Column("date_exploitation", "date"), Column("escale", "text"),
        Column("accostage", "datetime"), Column("depart", "datetime"), Column("duree_quai_h", "decimal", **_HOURS),
    ),
    "yard_occupancy": (
        Column("terminal", "terminal"), Column("date_exploitation", "date"),
        Column("teu_parc", "decimal", decimals=2, minimum=Decimal("0")), Column("capacite_teu", "int"),
        Column("taux_occupation_pct", "decimal", **_PCT),
    ),
    "equipment_availability": (
        Column("terminal", "terminal"), Column("date_exploitation", "date"),
        Column("type_engin", "choice", choices=EQUIPMENT_TYPES), Column("heures_panne", "decimal", **_HOURS),
        Column("heures_calendaires", "decimal", **_HOURS), Column("taux_dispo_pct", "decimal", **_PCT),
    ),
}


class LegacyInterfaceError(ValueError):
    """La sortie du module ne respecte pas l'interface."""


def _check_value(column: Column, value, terminal: str) -> str | None:
    kind = column.kind
    if value is None:
        return "valeur absente"
    if kind == "terminal":
        return None if value == terminal else f"terminal {value!r} au lieu de {terminal!r}"
    if kind == "date":
        ok = isinstance(value, date) and not isinstance(value, datetime)
        return None if ok else f"date attendue, reçu {type(value).__name__}"
    if kind == "datetime":
        if not isinstance(value, datetime):
            return f"datetime attendu, reçu {type(value).__name__}"
        return None if value.tzinfo is not None and value.utcoffset() is not None else "datetime sans fuseau"
    if kind == "int":
        ok = isinstance(value, int) and not isinstance(value, bool) and value >= 0
        return None if ok else f"entier positif ou nul attendu, reçu {value!r}"
    if kind in ("text", "choice"):
        if not isinstance(value, str) or not value:
            return f"texte non vide attendu, reçu {value!r}"
        if kind == "choice" and value not in column.choices:
            return f"{value!r} hors de {column.choices}"
        return None
    if kind == "decimal":
        if not isinstance(value, Decimal) or not value.is_finite():
            return f"Decimal attendu, reçu {type(value).__name__}"
        if value.as_tuple().exponent < -column.decimals:
            return f"plus de {column.decimals} décimales : {value}"
        if column.minimum is not None and value < column.minimum:
            return f"{value} inférieur à {column.minimum}"
        if column.maximum is not None and value > column.maximum:
            return f"{value} supérieur à {column.maximum}"
        return None
    return f"type de colonne inconnu : {kind}"


def validate_extracts(output: ExtractOutput, terminal: str, period_first: date, period_last: date) -> None:
    """Lève LegacyInterfaceError à la première sortie non conforme, avec sa position."""
    if not isinstance(output, dict):
        raise LegacyInterfaceError(f"dict attendu, reçu {type(output).__name__}")
    for key, rows in output.items():
        if not (isinstance(key, tuple) and len(key) == 2):
            raise LegacyInterfaceError(f"clé (date, extrait) attendue, reçu {key!r}")
        report_date, extract = key
        if extract not in EXTRACTS:
            raise LegacyInterfaceError(f"extrait inconnu : {extract!r}")
        if not isinstance(report_date, date) or isinstance(report_date, datetime):
            raise LegacyInterfaceError(f"date du rapport invalide : {report_date!r}")
        if not period_first <= report_date <= period_last:
            raise LegacyInterfaceError(f"date du rapport hors période : {report_date}")
        if not isinstance(rows, list):
            raise LegacyInterfaceError(f"{extract} {report_date} : liste de lignes attendue")
        columns = EXTRACTS[extract]
        for number, row in enumerate(rows, start=1):
            if not isinstance(row, tuple) or len(row) != len(columns):
                raise LegacyInterfaceError(
                    f"{extract} {report_date} ligne {number} : tuple de {len(columns)} valeurs attendu")
            for column, value in zip(columns, row):
                problem = _check_value(column, value, terminal)
                if problem:
                    raise LegacyInterfaceError(
                        f"{extract} {report_date} ligne {number}, colonne {column.name} : {problem}")
