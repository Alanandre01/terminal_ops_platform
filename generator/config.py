"""Paramètres du générateur, repris de generator/SPEC.md.

Tout ce qui est chiffré dans la spec est ici, pour qu'une valeur ne soit écrite qu'une fois.
Les dates des anomalies ne dépendent pas du --seed (SPEC.md, section 1).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import zoneinfo
from zoneinfo import ZoneInfo

# Toujours la base du paquet tzdata (requirements.txt), jamais celle du système : Windows n'en a
# pas, et celle de Linux peut être d'une autre version. Mêmes règles d'heure partout.
zoneinfo.reset_tzpath(to=[])
PARIS = ZoneInfo("Europe/Paris")
UTC = timezone.utc

PERIOD_FIRST = date(2026, 10, 1)
PERIOD_DAYS = 61
PERIOD_LAST = PERIOD_FIRST + timedelta(days=PERIOD_DAYS - 1)

# Début de la simulation : quelques jours avant le 1er octobre, pour que les escales
# déjà à quai et les arrêts en cours le 1er octobre aient un passé cohérent.
SIM_LEAD_DAYS = 4
# Les escales annoncées jusqu'à 3 jours après la période figurent dans les derniers fichiers.
ETA_LOOKAHEAD_DAYS = 3


def local_midnight_utc(day: date) -> int:
    """Minuit heure de Paris du jour donné, en secondes epoch UTC."""
    return int(datetime(day.year, day.month, day.day, tzinfo=PARIS).timestamp())


def local_time_utc(day: date, hour: int, minute: int = 0, fold: int = 0) -> int:
    """Heure de Paris d'un jour donné, en secondes epoch UTC."""
    return int(datetime(day.year, day.month, day.day, hour, minute, tzinfo=PARIS, fold=fold).timestamp())


def utc_ts(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> int:
    return int(datetime(year, month, day, hour, minute, tzinfo=UTC).timestamp())


def business_date(ts: int) -> date:
    """Journée d'exploitation (ADR 002) d'un horodatage UTC."""
    return datetime.fromtimestamp(ts, PARIS).date()


def period_days(first: date = PERIOD_FIRST, count: int = PERIOD_DAYS) -> list[date]:
    return [first + timedelta(days=i) for i in range(count)]


@dataclass(frozen=True)
class TerminalConfig:
    terminal: str
    tos: str
    base_moves: int
    capacity_teu: int
    arrivals_per_day: tuple[int, int]
    call_moves: tuple[int, int, int]  # moyenne, minimum, maximum
    qc_per_call: tuple[int, int]
    max_at_berth: int
    at_berth_oct1: tuple[int, int]
    qc_count: int
    sc_count: int


TERMINALS: dict[str, TerminalConfig] = {
    "T1": TerminalConfig("T1", "alpha", 5000, 24000, (2, 3), (900, 300, 2500), (2, 4), 3, (2, 3), 10, 40),
    "T2": TerminalConfig("T2", "alpha", 3500, 18000, (2, 3), (650, 200, 1800), (2, 3), 3, (2, 2), 8, 30),
    "T3": TerminalConfig("T3", "beta", 3000, 15000, (2, 2), (700, 200, 1500), (1, 3), 2, (2, 2), 6, 24),
    "T4": TerminalConfig("T4", "gamma", 2000, 9000, (1, 2), (600, 150, 1000), (1, 2), 2, (1, 1), 4, 16),
}

TOS_OF = {t: c.tos for t, c in TERMINALS.items()}

# Catégories neutres (docs/kpi_data_needs.md)
LOAD, DISCHARGE, RESTOW, YARD_SHIFT, GATE_IN, GATE_OUT = (
    "LOAD", "DISCHARGE", "RESTOW", "YARD_SHIFT", "GATE_IN", "GATE_OUT")
CATEGORIES = (LOAD, DISCHARGE, RESTOW, YARD_SHIFT, GATE_IN, GATE_OUT)
QUAY_CATEGORIES = (LOAD, DISCHARGE, RESTOW)

# Lieux neutres
VESSEL, YARD, GATE = "VESSEL", "YARD", "GATE"

# Part des lignes par catégorie (SPEC.md, section 2). Le quai découle des escales.
SHARE_YARD_SHIFT = 0.20
SHARE_GATE = 0.34  # GATE_IN + GATE_OUT
SHARE_NON_QUAY = SHARE_YARD_SHIFT + SHARE_GATE
# Part des lignes de restow parmi les lignes de quai : 2 % sur 46 %.
RESTOW_SHARE_OF_QUAY = 0.02 / 0.46

DAY_VARIATION = 0.15
SUNDAY_FACTOR = 0.70
GATE_HOURS = (5, 23)

# Escales
QC_RATE_PER_HOUR = (22.0, 30.0)
BERTH_OVERHEAD_HOURS = (2.0, 6.0)
BERTH_MIN_HOURS = 10.0
BERTH_MAX_HOURS = 48.0
ETA_ANNOUNCE_DAYS = 3
CANCEL_RATE_PLANNED = 0.01

# Conteneurs
OWNER_PREFIXES = (("OSTU", 0.40), ("NRVU", 0.15), ("QLNU", 0.15), ("KZRU", 0.15), ("ZPHU", 0.15))
ISO_TYPES = (("22G1", 1.0, 0.35), ("22R1", 1.0, 0.05), ("42G1", 2.0, 0.15),
             ("45G1", 2.0, 0.35), ("45R1", 2.0, 0.05), ("L5G1", 2.25, 0.05))
TEU_OF_ISO = {code: teu for code, teu, _ in ISO_TYPES}
WEIGHT_KG = (2000, 30000)
# Plage de numéros de série propre à chaque terminal : un conteneur n'est que sur un terminal.
SERIAL_RANGE = {"T1": (0, 250000), "T2": (250000, 500000), "T3": (500000, 750000), "T4": (750000, 1000000)}

# Parc
INITIAL_OCCUPANCY = 0.65
OCCUPANCY_RANGE = (0.55, 0.85)
T4_PEAK_OCCUPANCY = 0.88
T4_PEAK_DAY = date(2026, 11, 15)
HARD_CAP_OCCUPANCY = 0.95

# Engins et arrêts
BREAKDOWN_MEAN_INTERVAL_DAYS = 5.0
BREAKDOWN_HOURS = (2.0, 12.0)
MAINTENANCE_HOURS = (4.0, 8.0)
BREAKDOWN, MAINTENANCE = "BREAKDOWN", "MAINTENANCE"
QC, SC = "QC", "SC"

EQUIPMENT_EVENTS = {
    "sts7_in_service": date(2026, 10, 19),   # T3, STS-7
    "sc05_new_model": date(2026, 10, 29),    # T3, SC-05 : SCR-4 devient SCR-4E
    "sc27_transfer": date(2026, 11, 2),      # T1 SC27 devient T2 SC41
    "cavalier16_retired": date(2026, 11, 20),  # T4, plus dans la liste à partir de ce jour
}

REASONS = {
    "hydraulic": ("Hydraulic failure", "Défaut hydraulique"),
    "spreader": ("Spreader fault", "Défaut spreader"),
    "hoist_rope": ("Hoist rope damage", "Câble de levage endommagé"),
    "electrical": ("Electrical fault", "Panne électrique"),
    "brakes": ("Brake failure", "Défaut de freinage"),
    "tyres": ("Tyre damage", "Pneu endommagé"),
    "software": ("Control software error", "Erreur logiciel de commande"),
    "other": ("Other", "Autre"),
    "scheduled": ("Scheduled maintenance", "Entretien programmé"),
}
BREAKDOWN_REASONS = {QC: ("hydraulic", "spreader", "hoist_rope", "electrical", "brakes", "software", "other"),
                     SC: ("hydraulic", "spreader", "electrical", "brakes", "tyres", "software", "other")}

# Anomalies (SPEC.md, section 8)
AMBIGUOUS_DAY = date(2026, 10, 25)
AMBIGUOUS_MIN_MOVES = 20
DUPLICATE_RATE_T3 = 0.005
BAD_CHECK_DIGIT_MOVE_LINES = 0.002
BAD_CHECK_DIGIT_INITIAL_STOCK = 0.001
QUAY_WITHOUT_CALL_T4 = 0.01
ALPHA_CORRECTION_RATE = 0.005
BETA_MOVE_V2_RATE = 0.02
BETA_MOVE_V3_RATE = 0.002
BETA_CALL_V2_RATE = 0.03
SEAL_FILL_RATE = 0.90
SEAL_FROM = {"T2": date(2026, 10, 27), "T1": date(2026, 11, 16)}

RECTIFICATIONS = (
    # (terminal, journée, flux, version, jour de dépôt)
    ("T4", date(2026, 10, 8), "moves", 2, date(2026, 10, 10)),
    ("T4", date(2026, 11, 12), "moves", 2, date(2026, 11, 13)),
    ("T4", date(2026, 11, 12), "downtimes", 3, date(2026, 11, 18)),
)
RECT_MODIFIED, RECT_REMOVED, RECT_ADDED = 0.02, 0.005, 0.005

LATE_DAY = ("T3", date(2026, 10, 14), date(2026, 10, 19))  # terminal, journée, jour de dépôt (vers 10 h)
REFUSED_DEPOSIT = ("T1", date(2026, 10, 21))
LATE_DEPOSITS = (
    # (terminal, journée, dépôt en heure de Paris)
    ("T2", date(2026, 10, 6), datetime(2026, 10, 7, 5, 10)),
    ("T4", date(2026, 10, 16), datetime(2026, 10, 17, 9, 30)),
    ("T1", date(2026, 11, 3), datetime(2026, 11, 4, 4, 25)),
    ("T3", date(2026, 11, 19), datetime(2026, 11, 20, 7, 15)),
    ("T2", date(2026, 11, 26), datetime(2026, 11, 27, 6, 40)),
)
NORMAL_DEPOSIT_WINDOW = ((0, 30), (3, 30))  # J+1, heure de Paris
RECTIFICATION_DEPOSIT_HOURS = (9, 17)       # heure de Paris, choix du générateur (la spec ne fixe que le jour)

FEEDS = ("moves", "vessel_calls", "equipment", "downtimes", "yard_check")
INITIAL_STOCK_FEED = "initial_stock"
EXTENSION = {"alpha": "csv", "beta": "jsonl", "gamma": "csv"}
