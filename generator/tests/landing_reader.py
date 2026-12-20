"""Lecture des dépôts pour les tests : contrôle des manifestes et dernière version de chaque ligne.

Ce lecteur est volontairement indépendant de writers.py : il relit les fichiers comme le fera la
plateforme, pour que les tests vérifient ce qui est réellement déposé.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
UTC = ZoneInfo("UTC")
TOS_OF = {"T1": "alpha", "T2": "alpha", "T3": "beta", "T4": "gamma"}
ENCODING = {"alpha": "utf-8", "beta": "utf-8", "gamma": "cp1252"}

CATEGORY = {
    "alpha": {"LOAD": "LOAD", "DSCH": "DISCHARGE", "RSTW": "RESTOW", "YARD": "YARD_SHIFT",
              "RECV": "GATE_IN", "DLVR": "GATE_OUT"},
    "beta": {"LD": "LOAD", "DS": "DISCHARGE", "SH": "YARD_SHIFT", "GI": "GATE_IN", "GO": "GATE_OUT"},
    "gamma": {"20": "LOAD", "10": "DISCHARGE", "60": "RESTOW", "30": "YARD_SHIFT", "40": "GATE_IN",
              "50": "GATE_OUT"},
}
STATUS = {
    "alpha": {"PLANNED": "PLANNED", "IN_PROGRESS": "IN_PROGRESS", "DONE": "DONE", "CANCELLED": "CANCELLED"},
    "beta": {"PLN": "PLANNED", "WIP": "IN_PROGRESS", "CMP": "DONE", "CNL": "CANCELLED"},
    "gamma": {"PLANIFIÉ": "PLANNED", "EN COURS": "IN_PROGRESS", "TERMINÉ": "DONE", "ANNULÉ": "CANCELLED"},
}
LOCATION = {
    "alpha": {"VESSEL": "VESSEL", "YARD": "YARD", "GATE": "GATE"},
    "beta": {"VSL": "VESSEL", "YRD": "YARD", "GTE": "GATE"},
    "gamma": {"NAVIRE": "VESSEL", "PARC": "YARD", "PORTE": "GATE"},
}
DOWN_KIND = {"BRK": "BREAKDOWN", "PM": "MAINTENANCE", "FAILURE": "BREAKDOWN", "PLANNED": "MAINTENANCE",
             "PANNE": "BREAKDOWN", "MAINTENANCE": "MAINTENANCE"}


def canonical_container(text: str | None) -> str | None:
    if not text:
        return None
    return text.upper().replace(" ", "").replace("-", "")


def is_ambiguous_local(text: str) -> bool:
    return text.startswith("2026-10-25 02:")


def alpha_time(text: str, after: int | None = None) -> int | None:
    """Heure de Paris sans offset (ADR 002) : première occurrence, sauf une fin lue avant son début."""
    if not text:
        return None
    naive = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    ts = int(naive.replace(tzinfo=PARIS, fold=0).timestamp())
    if after is not None and ts < after:
        ts = int(naive.replace(tzinfo=PARIS, fold=1).timestamp())
    return ts


def beta_time(text: str | None) -> int | None:
    if text is None:
        return None
    return int(datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC).timestamp())


def gamma_time(text: str) -> int | None:
    return None if text == "" else int(text) // 1000


@dataclass
class DepositFile:
    path: Path
    feed: str
    version: int
    manifest: dict


@dataclass
class TerminalData:
    terminal: str
    tos: str
    manifests: list[tuple[Path, dict]] = field(default_factory=list)
    invalid_manifests: list[tuple[Path, str]] = field(default_factory=list)
    # (journée, flux) -> fichier retenu (version la plus haute d'un dépôt valide)
    files: dict[tuple[date, str], DepositFile] = field(default_factory=dict)
    moves: dict[str, dict] = field(default_factory=dict)  # dernière version de chaque mouvement
    calls: dict[str, dict] = field(default_factory=dict)
    downtimes: dict[str, dict] = field(default_factory=dict)
    yard: dict[date, dict] = field(default_factory=dict)
    initial_stock: list[dict] = field(default_factory=list)
    equipment: dict[date, list[dict]] = field(default_factory=dict)


def check_manifest(directory: Path, manifest: dict, tos: str) -> str | None:
    for entry in manifest["files"]:
        path = directory / entry["name"]
        if not path.exists():
            return f"fichier absent : {entry['name']}"
        content = path.read_bytes()
        if len(content) != entry["size_bytes"]:
            return f"taille fausse : {entry['name']}"
        rows = content.count(b"\n") - (0 if tos == "beta" else 1)
        if rows != entry["row_count"]:
            return f"nombre de lignes faux : {entry['name']}"
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            return f"SHA-256 faux : {entry['name']}"
    return None


def read_records(path: Path, tos: str) -> list[dict]:
    content = path.read_bytes().decode(ENCODING[tos])
    if tos == "beta":
        return [json.loads(line) for line in content.splitlines() if line]
    delimiter = "," if tos == "alpha" else ";"
    return list(csv.DictReader(io.StringIO(content), delimiter=delimiter))


def normalize_move(raw: dict, tos: str) -> dict:
    if tos == "alpha":
        start = alpha_time(raw["start_time"])
        end = alpha_time(raw["end_time"], after=start)
        return {"id": raw["move_id"], "version": 1, "category": CATEGORY[tos][raw["move_code"]],
                "status": STATUS[tos][raw["move_status"]], "container": canonical_container(raw["container_no"]),
                "iso": raw["iso_type"] or None, "origin": LOCATION[tos][raw["from_loc"]],
                "dest": LOCATION[tos][raw["to_loc"]], "che": raw["che_code"] or None,
                "call": raw["call_no"] or None, "start": start, "end": end,
                "ambiguous": is_ambiguous_local(raw["start_time"]) or is_ambiguous_local(raw["end_time"]),
                "raw_start": raw["start_time"], "raw_end": raw["end_time"],
                "corrected_from": raw["corrected_from_id"] or None}
    if tos == "beta":
        container = raw["container"] or {}
        category = "RESTOW" if raw["restow"] else CATEGORY[tos][raw["type"]]
        return {"id": raw["event_id"], "version": raw["version"], "category": category,
                "status": STATUS[tos][raw["status"]], "container": canonical_container(container.get("number")),
                "iso": container.get("iso"), "origin": LOCATION[tos][raw["route"]["from"]],
                "dest": LOCATION[tos][raw["route"]["to"]], "che": raw["equipment"], "call": raw["visit_id"],
                "start": beta_time(raw["started_at"]), "end": beta_time(raw["completed_at"]), "ambiguous": False}
    return {"id": raw["NUM_MVT"], "version": 1, "category": CATEGORY[tos][raw["CODE_MVT"]],
            "status": STATUS[tos][raw["STATUT"]], "container": canonical_container(raw["NUM_CONTENEUR"]),
            "iso": raw["TYPE_ISO"] or None, "origin": LOCATION[tos][raw["ORIGINE"]],
            "dest": LOCATION[tos][raw["DESTINATION"]], "che": raw["ENGIN"] or None,
            "call": raw["NUM_ESCALE"] or None, "start": gamma_time(raw["DEBUT_MS"]),
            "end": gamma_time(raw["FIN_MS"]), "ambiguous": False}


def normalize_call(raw: dict, tos: str) -> dict:
    if tos == "alpha":
        return {"id": raw["call_no"], "version": 1, "eta": alpha_time(raw["eta"]), "ata": alpha_time(raw["ata"]),
                "berthed": alpha_time(raw["berthed_at"]), "departed": alpha_time(raw["departed_at"])}
    if tos == "beta":
        return {"id": raw["visit_id"], "version": raw["version"], "eta": beta_time(raw["eta"]),
                "ata": beta_time(raw["ata"]), "berthed": beta_time(raw["berthed_at"]),
                "departed": beta_time(raw["departed_at"])}
    return {"id": raw["NUM_ESCALE"], "version": 1, "eta": gamma_time(raw["ETA_MS"]), "ata": gamma_time(raw["ATA_MS"]),
            "berthed": gamma_time(raw["ACCOSTAGE_MS"]), "departed": gamma_time(raw["DEPART_MS"])}


def normalize_downtime(raw: dict, tos: str) -> dict:
    if tos == "alpha":
        start = alpha_time(raw["start_time"])
        return {"id": raw["downtime_id"], "che": raw["che_code"], "kind": DOWN_KIND[raw["downtime_type"]],
                "start": start, "end": alpha_time(raw["end_time"], after=start),
                "ambiguous": is_ambiguous_local(raw["start_time"]) or is_ambiguous_local(raw["end_time"]),
                "raw_start": raw["start_time"], "raw_end": raw["end_time"]}
    if tos == "beta":
        return {"id": raw["downtime_id"], "che": raw["equipment_id"], "kind": DOWN_KIND[raw["category"]],
                "start": beta_time(raw["from"]), "end": beta_time(raw["to"]), "ambiguous": False}
    return {"id": raw["NUM_ARRET"], "che": raw["CODE_ENGIN"], "kind": DOWN_KIND[raw["TYPE_ARRET"]],
            "start": gamma_time(raw["DEBUT_MS"]), "end": gamma_time(raw["FIN_MS"]), "ambiguous": False}


def normalize_yard(raw: dict, tos: str) -> dict:
    if tos == "alpha":
        return {"count": int(raw["container_count"]), "teu": float(raw["teu_count"])}
    if tos == "beta":
        return {"count": raw["boxes"], "teu": float(raw["teu"])}
    return {"count": int(raw["NB_CONTENEURS"]), "teu": float(raw["TEU"])}


def normalize_stock(raw: dict, tos: str) -> dict:
    if tos == "alpha":
        return {"container": canonical_container(raw["container_no"]), "iso": raw["iso_type"]}
    if tos == "beta":
        return {"container": canonical_container(raw["container"]["number"]), "iso": raw["container"]["iso"]}
    return {"container": canonical_container(raw["NUM_CONTENEUR"]), "iso": raw["TYPE_ISO"]}


def normalize_equipment(raw: dict, tos: str) -> dict:
    if tos == "alpha":
        return {"code": raw["che_code"], "type": raw["che_type"], "status": raw["status"]}
    if tos == "beta":
        return {"code": raw["equipment_id"], "type": raw["kind"], "status": raw["state"]}
    return {"code": raw["CODE_ENGIN"], "type": raw["TYPE_ENGIN"], "status": raw["STATUT"]}


def load_terminal(root: Path, terminal: str) -> TerminalData:
    tos = TOS_OF[terminal]
    data = TerminalData(terminal, tos)
    base = root / "landing" / f"tos={tos}" / f"terminal={terminal}"
    for day_dir in sorted(base.iterdir()):
        day = date.fromisoformat(day_dir.name.split("=")[1])
        for manifest_path in sorted(day_dir.glob(f"{terminal}_manifest_*.json")):
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            data.manifests.append((manifest_path, manifest))
            problem = check_manifest(day_dir, manifest, tos)
            if problem:
                data.invalid_manifests.append((manifest_path, problem))
                continue
            for entry in manifest["files"]:
                key = (day, entry["feed"])
                current = data.files.get(key)
                if current is None or manifest["version"] > current.version:
                    data.files[key] = DepositFile(day_dir / entry["name"], entry["feed"], manifest["version"], manifest)

    for (day, feed), deposit in sorted(data.files.items(), key=lambda item: item[0]):
        raws = read_records(deposit.path, tos)
        if feed == "moves":
            for record in sorted((normalize_move(r, tos) for r in raws), key=lambda r: r["version"]):
                record["day"], record["file"] = day, deposit.path.name
                data.moves[record["id"]] = record
        elif feed == "vessel_calls":
            for record in sorted((normalize_call(r, tos) for r in raws), key=lambda r: r["version"]):
                record["day"] = day
                data.calls[record["id"]] = record
        elif feed == "downtimes":
            for record in (normalize_downtime(r, tos) for r in raws):
                record["day"] = day
                data.downtimes[record["id"]] = record
        elif feed == "yard_check":
            data.yard[day] = normalize_yard(raws[0], tos)
        elif feed == "initial_stock":
            data.initial_stock = [normalize_stock(r, tos) for r in raws]
        elif feed == "equipment":
            data.equipment[day] = [normalize_equipment(r, tos) for r in raws]
    return data
