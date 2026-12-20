"""Colonnes, encodages et formats de SPEC.md, section 5, et de l'accord d'interface, section 4."""

from __future__ import annotations

import json
import re

import pytest

import config as C

ALPHA_HEADERS = {
    "moves": "move_id,move_code,move_status,container_no,iso_type,weight_kg,from_loc,to_loc,che_code,call_no,"
             "start_time,end_time,corrected_from_id",
    "vessel_calls": "call_no,vessel_imo,vessel_name,voyage,eta,ata,berthed_at,departed_at",
    "equipment": "che_code,che_type,model,in_service_since,status",
    "downtimes": "downtime_id,che_code,downtime_type,start_time,end_time,reason",
    "yard_check": "check_date,container_count,teu_count",
    "initial_stock": "container_no,iso_type,weight_kg,in_yard_since",
}
GAMMA_HEADERS = {
    "moves": "NUM_MVT;CODE_MVT;STATUT;NUM_CONTENEUR;TYPE_ISO;POIDS_LB;ORIGINE;DESTINATION;ENGIN;NUM_ESCALE;"
             "DEBUT_MS;FIN_MS",
    "vessel_calls": "NUM_ESCALE;IMO;NOM_NAVIRE;VOYAGE;ETA_MS;ATA_MS;ACCOSTAGE_MS;DEPART_MS",
    "equipment": "CODE_ENGIN;TYPE_ENGIN;MODELE;MISE_EN_SERVICE;STATUT",
    "downtimes": "NUM_ARRET;CODE_ENGIN;TYPE_ARRET;DEBUT_MS;FIN_MS;MOTIF",
    "yard_check": "DATE_CONTROLE;NB_CONTENEURS;TEU",
    "initial_stock": "NUM_CONTENEUR;TYPE_ISO;POIDS_LB;ENTREE_PARC_MS",
}
BETA_KEYS = {
    "moves": ["event_id", "version", "type", "restow", "status", "container", "route", "equipment", "visit_id",
              "started_at", "completed_at"],
    "vessel_calls": ["visit_id", "version", "vessel", "eta", "ata", "berthed_at", "departed_at"],
    "equipment": ["equipment_id", "kind", "model", "in_service_since", "state"],
    "downtimes": ["downtime_id", "equipment_id", "category", "from", "to", "cause"],
    "yard_check": ["as_of", "boxes", "teu"],
    "initial_stock": ["container", "in_yard_since"],
}


def _first_line(path, encoding="utf-8") -> str:
    return path.read_bytes().decode(encoding).split("\n", 1)[0]


@pytest.mark.parametrize("feed", sorted(ALPHA_HEADERS))
def test_alpha_and_gamma_headers(run_a, feed):
    alpha = run_a / f"landing/tos=alpha/terminal=T2/date=2026-10-01/T2_{feed}_20261001_v01.csv"
    gamma = run_a / f"landing/tos=gamma/terminal=T4/date=2026-10-01/T4_{feed}_20261001_v01.csv"
    assert _first_line(alpha) == ALPHA_HEADERS[feed]
    assert _first_line(gamma, "cp1252") == GAMMA_HEADERS[feed]


@pytest.mark.parametrize("feed", sorted(BETA_KEYS))
def test_beta_keys_in_order(run_a, feed):
    path = run_a / f"landing/tos=beta/terminal=T3/date=2026-10-01/T3_{feed}_20261001_v01.jsonl"
    first = json.loads(path.read_text(encoding="utf-8").split("\n", 1)[0])
    assert list(first) == BETA_KEYS[feed]


def test_seal_number_appears_without_notice(run_a):
    for terminal, start in C.SEAL_FROM.items():
        for offset, expected in ((-1, False), (0, True)):
            day = start.fromordinal(start.toordinal() + offset)
            path = (run_a / f"landing/tos=alpha/terminal={terminal}/date={day.isoformat()}"
                    / f"{terminal}_moves_{day:%Y%m%d}_v01.csv")
            assert _first_line(path).endswith(",seal_number") is expected


def test_files_use_lf_and_expected_encodings(run_a):
    for path in run_a.glob("landing/**/*.*"):
        content = path.read_bytes()
        assert b"\r" not in content, path.name
        assert not content.startswith(b"\xef\xbb\xbf"), path.name
    gamma = (run_a / "landing/tos=gamma/terminal=T4/date=2026-10-05/T4_moves_20261005_v01.csv").read_bytes()
    text = gamma.decode("cp1252")
    assert "TERMINÉ" in text
    with pytest.raises(UnicodeDecodeError):
        gamma.decode("utf-8")


def test_timestamp_and_number_formats(run_a):
    alpha = (run_a / "landing/tos=alpha/terminal=T1/date=2026-10-05/T1_moves_20261005_v01.csv").read_text()
    assert re.search(r",\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},", alpha)
    beta = (run_a / "landing/tos=beta/terminal=T3/date=2026-10-05/T3_moves_20261005_v01.jsonl").read_text()
    assert re.search(r'"started_at": "\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z"', beta)
    assert re.search(r'"weight_t": \d+\.\d{3}[,}]', beta)
    assert re.search(r'"number": "[A-Z]{4} \d{6}-\d"', beta)
    gamma = (run_a / "landing/tos=gamma/terminal=T4/date=2026-10-05/T4_moves_20261005_v01.csv").read_bytes()
    text = gamma.decode("cp1252")
    assert re.search(r";\d{13};\d{13}\n", text)
    assert re.search(r";[a-z]{4}\d{7};", text)
    assert re.search(r";[a-z]{4} \d{6} \d;", text)
