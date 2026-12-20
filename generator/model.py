"""Modèle neutre de la simulation, en UTC (secondes epoch).

Ces objets décrivent ce qui s'est vraiment passé sur un terminal, avant les anomalies de
fichier et la mise au format d'un TOS. Les identifiants propres à chaque TOS sont posés par
la couche de mise au format (anomalies.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(slots=True)
class Container:
    uid: int
    number: str  # forme canonique, 11 caractères, chiffre de contrôle juste
    iso: str
    teu: float
    weight_kg: int
    in_yard_since: int | None = None


@dataclass(slots=True)
class Equipment:
    code: str
    kind: str  # QC ou SC
    in_service_since: date
    models: list[tuple[date | None, str]]  # (à partir du, modèle), triés
    active_from: date | None = None   # premier jour dans la liste ; None = avant la période
    active_until: date | None = None  # premier jour hors de la liste ; None = jamais retiré

    def model_on(self, day: date) -> str:
        current = self.models[0][1]
        for start, model in self.models:
            if start is None or start <= day:
                current = model
        return current

    def listed_on(self, day: date) -> bool:
        if self.active_from is not None and day < self.active_from:
            return False
        if self.active_until is not None and day >= self.active_until:
            return False
        return True


@dataclass(slots=True)
class Downtime:
    uid: int
    che: str
    kind: str  # BREAKDOWN ou MAINTENANCE
    start: int
    end: int
    reason: str  # clé de config.REASONS
    tag: str = ""  # cas forcé par la spec (heure ambiguë, rectificatif)
    tos_id: str = ""


@dataclass(slots=True)
class Call:
    uid: int
    code: str  # numéro d'escale au format du TOS
    imo: str
    vessel_name: str
    voyage: str
    eta: int
    ata: int
    berthed: int
    departed: int
    qcs: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Move:
    uid: int
    category: str
    origin: str
    dest: str
    created: int
    container: Container | None = None
    che: str | None = None
    call: Call | None = None
    start: int | None = None
    end: int | None = None
    cancelled: int | None = None
    restow_pair: int | None = None  # uid de l'autre ligne du restow
    tag: str = ""  # cas forcé par la spec (heure ambiguë)
    tos_id: str = ""
    seal: str | None = None

    @property
    def final_time(self) -> int | None:
        if self.end is not None:
            return self.end
        return self.cancelled


@dataclass
class TerminalTruth:
    """Résultat de la simulation d'un terminal."""

    terminal: str
    tos: str
    capacity_teu: int
    equipment: list[Equipment]
    downtimes: list[Downtime]
    calls: list[Call]
    moves: list[Move]
    initial_stock: list[Container]
    # journée -> (conteneurs, TEU) en parc à la fin de la journée
    yard_end_of_day: dict[date, tuple[int, float]]
