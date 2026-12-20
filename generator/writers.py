"""Mise au format de chaque TOS (SPEC.md, sections 4 et 5, accord d'interface, section 4).

Chaque fonction reçoit les lignes neutres d'un fichier et renvoie ses octets. Fins de ligne LF,
format des nombres fixé, aucune dépendance à l'heure réelle ni au hachage de Python.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import date, datetime

import config as C

# ---------------------------------------------------------------- codes par TOS (SPEC.md, section 4)
MOVE_CODES = {
    "alpha": {C.LOAD: "LOAD", C.DISCHARGE: "DSCH", C.RESTOW: "RSTW", C.YARD_SHIFT: "YARD",
              C.GATE_IN: "RECV", C.GATE_OUT: "DLVR"},
    "beta": {C.LOAD: "LD", C.DISCHARGE: "DS", C.YARD_SHIFT: "SH", C.GATE_IN: "GI", C.GATE_OUT: "GO"},
    "gamma": {C.LOAD: "20", C.DISCHARGE: "10", C.RESTOW: "60", C.YARD_SHIFT: "30",
              C.GATE_IN: "40", C.GATE_OUT: "50"},
}
MOVE_STATUS = {
    "alpha": {"PLANNED": "PLANNED", "IN_PROGRESS": "IN_PROGRESS", "DONE": "DONE", "CANCELLED": "CANCELLED"},
    "beta": {"PLANNED": "PLN", "IN_PROGRESS": "WIP", "DONE": "CMP", "CANCELLED": "CNL"},
    "gamma": {"PLANNED": "PLANIFIÉ", "IN_PROGRESS": "EN COURS", "DONE": "TERMINÉ", "CANCELLED": "ANNULÉ"},
}
LOCATIONS = {
    "alpha": {C.VESSEL: "VESSEL", C.YARD: "YARD", C.GATE: "GATE"},
    "beta": {C.VESSEL: "VSL", C.YARD: "YRD", C.GATE: "GTE"},
    "gamma": {C.VESSEL: "NAVIRE", C.YARD: "PARC", C.GATE: "PORTE"},
}
EQUIPMENT_TYPES = {"alpha": {C.QC: "QC", C.SC: "SC"}, "beta": {C.QC: "STS", C.SC: "SC"},
                   "gamma": {C.QC: "PORTIQUE", C.SC: "CAVALIER"}}
EQUIPMENT_STATUS = {
    "alpha": {"AVAILABLE": "AVAILABLE", "DOWN": "DOWN", "MAINT": "MAINT"},
    "beta": {"AVAILABLE": "OK", "DOWN": "KO", "MAINT": "PM"},
    "gamma": {"AVAILABLE": "DISPONIBLE", "DOWN": "EN PANNE", "MAINT": "EN MAINTENANCE"},
}
DOWNTIME_TYPES = {"alpha": {C.BREAKDOWN: "BRK", C.MAINTENANCE: "PM"},
                  "beta": {C.BREAKDOWN: "FAILURE", C.MAINTENANCE: "PLANNED"},
                  "gamma": {C.BREAKDOWN: "PANNE", C.MAINTENANCE: "MAINTENANCE"}}

# ---------------------------------------------------------------- colonnes (SPEC.md, section 5)
ALPHA_COLUMNS = {
    "moves": ["move_id", "move_code", "move_status", "container_no", "iso_type", "weight_kg", "from_loc",
              "to_loc", "che_code", "call_no", "start_time", "end_time", "corrected_from_id"],
    "vessel_calls": ["call_no", "vessel_imo", "vessel_name", "voyage", "eta", "ata", "berthed_at", "departed_at"],
    "equipment": ["che_code", "che_type", "model", "in_service_since", "status"],
    "downtimes": ["downtime_id", "che_code", "downtime_type", "start_time", "end_time", "reason"],
    "yard_check": ["check_date", "container_count", "teu_count"],
    "initial_stock": ["container_no", "iso_type", "weight_kg", "in_yard_since"],
}
ALPHA_SEAL_COLUMN = "seal_number"
GAMMA_COLUMNS = {
    "moves": ["NUM_MVT", "CODE_MVT", "STATUT", "NUM_CONTENEUR", "TYPE_ISO", "POIDS_LB", "ORIGINE",
              "DESTINATION", "ENGIN", "NUM_ESCALE", "DEBUT_MS", "FIN_MS"],
    "vessel_calls": ["NUM_ESCALE", "IMO", "NOM_NAVIRE", "VOYAGE", "ETA_MS", "ATA_MS", "ACCOSTAGE_MS", "DEPART_MS"],
    "equipment": ["CODE_ENGIN", "TYPE_ENGIN", "MODELE", "MISE_EN_SERVICE", "STATUT"],
    "downtimes": ["NUM_ARRET", "CODE_ENGIN", "TYPE_ARRET", "DEBUT_MS", "FIN_MS", "MOTIF"],
    "yard_check": ["DATE_CONTROLE", "NB_CONTENEURS", "TEU"],
    "initial_stock": ["NUM_CONTENEUR", "TYPE_ISO", "POIDS_LB", "ENTREE_PARC_MS"],
}
BETA_KEYS = {
    "moves": ["event_id", "version", "type", "restow", "status", "container", "route", "equipment",
              "visit_id", "started_at", "completed_at"],
    "vessel_calls": ["visit_id", "version", "vessel", "eta", "ata", "berthed_at", "departed_at"],
    "equipment": ["equipment_id", "kind", "model", "in_service_since", "state"],
    "downtimes": ["downtime_id", "equipment_id", "category", "from", "to", "cause"],
    "yard_check": ["as_of", "boxes", "teu"],
    "initial_stock": ["container", "in_yard_since"],
}

LB_PER_KG = 2.20462262185


# ---------------------------------------------------------------- formats élémentaires
def alpha_ts(ts: int | None) -> str:
    if ts is None:
        return ""
    return datetime.fromtimestamp(ts, C.PARIS).strftime("%Y-%m-%d %H:%M:%S")


def beta_ts(ts: int | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, C.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def gamma_ts(ts: int | None) -> str:
    return "" if ts is None else str(ts * 1000)


def gamma_date(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def _empty(value) -> str:
    return "" if value is None else str(value)


def beta_container(number: str) -> str:
    return f"{number[:4]} {number[4:10]}-{number[10]}"


def gamma_container(number: str, spaced: bool) -> str:
    low = number.lower()
    return f"{low[:4]} {low[4:10]} {low[10]}" if spaced else low


def _gamma_spaced(seed: int, terminal: str, record_id: str, number: str) -> bool:
    """5 % des numéros Gamma avec espaces, tirés par ligne de façon stable d'une version à l'autre."""
    digest = hashlib.sha256(f"{seed}|{terminal}|spaces|{record_id}|{number}".encode()).digest()
    return digest[0] * 256 + digest[1] < 0.05 * 65536


class Fixed:
    """Nombre JSON écrit avec un nombre fixe de décimales (24.180, 9711.25)."""

    def __init__(self, value: float, decimals: int):
        self.text = f"{value:.{decimals}f}"


def _json_value(value) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, Fixed):
        return value.text
    if isinstance(value, int):
        return str(value)
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(k)}: {_json_value(v)}" for k, v in value.items()) + "}"
    return json.dumps(value, ensure_ascii=False)


def _csv_bytes(header: list[str], rows: list[list[str]], delimiter: str, encoding: str) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().encode(encoding)


# ---------------------------------------------------------------- Alpha
def _alpha(feed: str, rows: list[dict], seal: bool) -> bytes:
    tos = "alpha"
    header = list(ALPHA_COLUMNS[feed])
    out: list[list[str]] = []
    if feed == "moves":
        if seal:
            header.append(ALPHA_SEAL_COLUMN)
        for r in rows:
            line = [r["id"], MOVE_CODES[tos][r["category"]], MOVE_STATUS[tos][r["status"]], _empty(r["container"]),
                    _empty(r["iso"]), _empty(r["weight_kg"]), LOCATIONS[tos][r["origin"]], LOCATIONS[tos][r["dest"]],
                    _empty(r["che"]), _empty(r["call"]), alpha_ts(r["start"]), alpha_ts(r["end"]),
                    _empty(r["corrected_from"])]
            if seal:
                line.append(_empty(r["seal"]))
            out.append(line)
    elif feed == "vessel_calls":
        out = [[r["id"], r["imo"], r["name"], r["voyage"], alpha_ts(r["eta"]), alpha_ts(r["ata"]),
                alpha_ts(r["berthed"]), alpha_ts(r["departed"])] for r in rows]
    elif feed == "equipment":
        out = [[r["id"], EQUIPMENT_TYPES[tos][r["kind"]], r["model"], r["since"].isoformat(),
                EQUIPMENT_STATUS[tos][r["status"]]] for r in rows]
    elif feed == "downtimes":
        out = [[r["id"], r["che"], DOWNTIME_TYPES[tos][r["kind"]], alpha_ts(r["start"]), alpha_ts(r["end"]),
                C.REASONS[r["reason"]][0]] for r in rows]
    elif feed == "yard_check":
        out = [[r["day"].isoformat(), str(r["count"]), f"{r['teu']:.2f}"] for r in rows]
    else:
        out = [[r["container"], r["iso"], str(r["weight_kg"]), alpha_ts(r["since"])] for r in rows]
    return _csv_bytes(header, out, ",", "utf-8")


# ---------------------------------------------------------------- Beta
def _beta_object(feed: str, r: dict) -> dict:
    tos = "beta"
    if feed == "moves":
        restow = r["category"] == C.RESTOW
        code = ("DS" if r["origin"] == C.VESSEL else "LD") if restow else MOVE_CODES[tos][r["category"]]
        container = None
        if r["container"] is not None:
            container = {"number": beta_container(r["container"]), "iso": r["iso"],
                         "weight_t": Fixed(r["weight_kg"] / 1000, 3)}
        return {"event_id": r["id"], "version": r["version"], "type": code, "restow": restow,
                "status": MOVE_STATUS[tos][r["status"]], "container": container,
                "route": {"from": LOCATIONS[tos][r["origin"]], "to": LOCATIONS[tos][r["dest"]]},
                "equipment": r["che"], "visit_id": r["call"], "started_at": beta_ts(r["start"]),
                "completed_at": beta_ts(r["end"])}
    if feed == "vessel_calls":
        return {"visit_id": r["id"], "version": r["version"],
                "vessel": {"imo": r["imo"], "name": r["name"], "voyage": r["voyage"]},
                "eta": beta_ts(r["eta"]), "ata": beta_ts(r["ata"]), "berthed_at": beta_ts(r["berthed"]),
                "departed_at": beta_ts(r["departed"])}
    if feed == "equipment":
        return {"equipment_id": r["id"], "kind": EQUIPMENT_TYPES[tos][r["kind"]], "model": r["model"],
                "in_service_since": r["since"].isoformat(), "state": EQUIPMENT_STATUS[tos][r["status"]]}
    if feed == "downtimes":
        return {"downtime_id": r["id"], "equipment_id": r["che"], "category": DOWNTIME_TYPES[tos][r["kind"]],
                "from": beta_ts(r["start"]), "to": beta_ts(r["end"]), "cause": C.REASONS[r["reason"]][0]}
    if feed == "yard_check":
        return {"as_of": beta_ts(r["as_of"]), "boxes": r["count"], "teu": Fixed(r["teu"], 2)}
    return {"container": {"number": beta_container(r["container"]), "iso": r["iso"],
                          "weight_t": Fixed(r["weight_kg"] / 1000, 3)},
            "in_yard_since": beta_ts(r["since"])}


def _beta(feed: str, rows: list[dict]) -> bytes:
    lines = [_json_value(_beta_object(feed, r)) + "\n" for r in rows]
    return "".join(lines).encode("utf-8")


# ---------------------------------------------------------------- Gamma
def _gamma(feed: str, rows: list[dict], seed: int, terminal: str) -> bytes:
    tos = "gamma"
    header = GAMMA_COLUMNS[feed]

    def container(r: dict) -> str:
        if r["container"] is None:
            return ""
        return gamma_container(r["container"], _gamma_spaced(seed, terminal, r.get("id", ""), r["container"]))

    def pounds(kg) -> str:
        return "" if kg is None else str(int(round(kg * LB_PER_KG)))

    if feed == "moves":
        out = [[r["id"], MOVE_CODES[tos][r["category"]], MOVE_STATUS[tos][r["status"]], container(r),
                _empty(r["iso"]), pounds(r["weight_kg"]), LOCATIONS[tos][r["origin"]], LOCATIONS[tos][r["dest"]],
                _empty(r["che"]), _empty(r["call"]), gamma_ts(r["start"]), gamma_ts(r["end"])] for r in rows]
    elif feed == "vessel_calls":
        out = [[r["id"], r["imo"], r["name"], r["voyage"], gamma_ts(r["eta"]), gamma_ts(r["ata"]),
                gamma_ts(r["berthed"]), gamma_ts(r["departed"])] for r in rows]
    elif feed == "equipment":
        out = [[r["id"], EQUIPMENT_TYPES[tos][r["kind"]], r["model"], gamma_date(r["since"]),
                EQUIPMENT_STATUS[tos][r["status"]]] for r in rows]
    elif feed == "downtimes":
        out = [[r["id"], r["che"], DOWNTIME_TYPES[tos][r["kind"]], gamma_ts(r["start"]), gamma_ts(r["end"]),
                C.REASONS[r["reason"]][1]] for r in rows]
    elif feed == "yard_check":
        out = [[gamma_date(r["day"]), str(r["count"]), f"{r['teu']:.2f}"] for r in rows]
    else:
        out = [[container(r), r["iso"], pounds(r["weight_kg"]), gamma_ts(r["since"])] for r in rows]
    return _csv_bytes(header, out, ";", "cp1252")


def render(tos: str, terminal: str, feed: str, rows: list[dict], day: date, seed: int) -> bytes:
    if tos == "alpha":
        seal_from = C.SEAL_FROM.get(terminal)
        return _alpha(feed, rows, seal=seal_from is not None and day >= seal_from and feed == "moves")
    if tos == "beta":
        return _beta(feed, rows)
    return _gamma(feed, rows, seed, terminal)
