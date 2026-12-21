"""Ce que l'accord d'interface (version 1) et `generator/SPEC.md` (section 5) promettent pour chaque fichier.

Ce module est la seule source des colonnes attendues : le contrôle d'en-tête et les `COPY INTO`
s'en servent, et un test vérifie que les tables de `ingestion/sql/` ont les mêmes colonnes.
"""

from __future__ import annotations

from datetime import date

TOS_OF_TERMINAL = {"T1": "alpha", "T2": "alpha", "T3": "beta", "T4": "gamma"}

DAILY_FEEDS = ("moves", "vessel_calls", "equipment", "downtimes", "yard_check")
INITIAL_STOCK = "initial_stock"
FEEDS = DAILY_FEEDS + (INITIAL_STOCK,)

# Le stock initial est déposé une seule fois, avec cette journée (accord, section 1).
INITIAL_STOCK_DATE = date(2026, 10, 1)

EXTENSION = {"alpha": "csv", "beta": "jsonl", "gamma": "csv"}

# Séparateur et encodage Python des CSV (accord, section 4). Beta est en UTF-8.
CSV_DIALECT = {"alpha": (",", "utf-8"), "gamma": (";", "cp1252")}
JSONL_ENCODING = "utf-8"

# Colonnes des CSV, dans l'ordre du fichier (SPEC, sections 5.1 et 5.3).
CSV_COLUMNS: dict[tuple[str, str], tuple[str, ...]] = {
    ("alpha", "moves"): (
        "move_id", "move_code", "move_status", "container_no", "iso_type", "weight_kg",
        "from_loc", "to_loc", "che_code", "call_no", "start_time", "end_time", "corrected_from_id",
    ),
    ("alpha", "vessel_calls"): (
        "call_no", "vessel_imo", "vessel_name", "voyage", "eta", "ata", "berthed_at", "departed_at",
    ),
    ("alpha", "equipment"): ("che_code", "che_type", "model", "in_service_since", "status"),
    ("alpha", "downtimes"): ("downtime_id", "che_code", "downtime_type", "start_time", "end_time", "reason"),
    ("alpha", "yard_check"): ("check_date", "container_count", "teu_count"),
    ("alpha", "initial_stock"): ("container_no", "iso_type", "weight_kg", "in_yard_since"),
    ("gamma", "moves"): (
        "NUM_MVT", "CODE_MVT", "STATUT", "NUM_CONTENEUR", "TYPE_ISO", "POIDS_LB",
        "ORIGINE", "DESTINATION", "ENGIN", "NUM_ESCALE", "DEBUT_MS", "FIN_MS",
    ),
    ("gamma", "vessel_calls"): (
        "NUM_ESCALE", "IMO", "NOM_NAVIRE", "VOYAGE", "ETA_MS", "ATA_MS", "ACCOSTAGE_MS", "DEPART_MS",
    ),
    ("gamma", "equipment"): ("CODE_ENGIN", "TYPE_ENGIN", "MODELE", "MISE_EN_SERVICE", "STATUT"),
    ("gamma", "downtimes"): ("NUM_ARRET", "CODE_ENGIN", "TYPE_ARRET", "DEBUT_MS", "FIN_MS", "MOTIF"),
    ("gamma", "yard_check"): ("DATE_CONTROLE", "NB_CONTENEURS", "TEU"),
    ("gamma", "initial_stock"): ("NUM_CONTENEUR", "TYPE_ISO", "POIDS_LB", "ENTREE_PARC_MS"),
}

# Colonnes ajoutées en fin de ligne sans préavis, que la table brute connaît déjà (décision 6 du J6).
# Elles déclenchent une alerte, mais sont chargées. Toute autre colonne ajoutée est signalée et ignorée.
KNOWN_ADDED_COLUMNS: dict[tuple[str, str], tuple[str, ...]] = {
    ("alpha", "moves"): ("seal_number",),
}

# Clés de chaque objet Beta, aplaties avec un point pour les objets imbriqués (SPEC, section 5.2).
# L'ordre ne compte pas en JSON ; toutes les clés sont toujours présentes, à `null` si vides.
BETA_KEYS: dict[str, frozenset[str]] = {
    "moves": frozenset({
        "event_id", "version", "type", "restow", "status", "container.number", "container.iso",
        "container.weight_t", "route.from", "route.to", "equipment", "visit_id", "started_at",
        "completed_at",
    }),
    "vessel_calls": frozenset({
        "visit_id", "version", "vessel.imo", "vessel.name", "vessel.voyage", "eta", "ata",
        "berthed_at", "departed_at",
    }),
    "equipment": frozenset({"equipment_id", "kind", "model", "in_service_since", "state"}),
    "downtimes": frozenset({"downtime_id", "equipment_id", "category", "from", "to", "cause"}),
    "yard_check": frozenset({"as_of", "boxes", "teu"}),
    "initial_stock": frozenset({"container.number", "container.iso", "container.weight_t", "in_yard_since"}),
}

# Colonnes de traçabilité de chaque table brute (décision 7 du J6), dans cet ordre.
METADATA_COLUMNS = ("SOURCE_FILE", "SOURCE_ROW_NUMBER", "LOADED_AT", "LOAD_ID")


def schema_of(tos: str) -> str:
    return f"TOS_{tos.upper()}"


def table_of(tos: str, feed: str) -> str:
    """Nom complet de la table brute d'un flux : une table par TOS et par flux (ADR 004)."""
    return f"TOP_RAW.{schema_of(tos)}.{feed.upper()}"


def loaded_columns(tos: str, feed: str) -> tuple[str, ...]:
    """Colonnes de données de la table, en majuscules, sans les colonnes de traçabilité."""
    if tos == "beta":
        return ("RECORD",)
    columns = CSV_COLUMNS[(tos, feed)] + KNOWN_ADDED_COLUMNS.get((tos, feed), ())
    return tuple(c.upper() for c in columns)


def expected_feeds(business_date: date) -> tuple[str, ...]:
    """Flux d'un dépôt complet (`v01`, ou version suivante d'un dépôt refusé)."""
    if business_date == INITIAL_STOCK_DATE:
        return FEEDS
    return DAILY_FEEDS
