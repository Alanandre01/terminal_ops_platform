"""Interface de legacy_quirks (SPEC.md, section 9) : colonnes, types et déterminisme, jamais les valeurs.

Les tests sur le faux module vérifient le contrôle d'interface dès aujourd'hui. Les tests sur le
vrai module sont ignorés tant que generator/legacy_quirks/ n'existe pas.
"""

from __future__ import annotations

import hashlib
import random
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

import config as C
from feeds import TerminalFeeds
from legacy_interface import EXTRACTS, LegacyContext, LegacyInterfaceError, validate_extracts
from legacy_output import build_world, load_builder, render_extract
from simulation import simulate
from tests import fake_legacy

HEADERS = {
    "moves_daily": "terminal;date_exploitation;categorie;nb_mouvements",
    "qc_productivity": "terminal;date_exploitation;escale;portique;nb_mouvements;heures_travail;mvts_par_heure",
    "berth_time": "terminal;date_exploitation;escale;accostage;depart;duree_quai_h",
    "yard_occupancy": "terminal;date_exploitation;teu_parc;capacite_teu;taux_occupation_pct",
    "equipment_availability": "terminal;date_exploitation;type_engin;heures_panne;heures_calendaires;taux_dispo_pct",
}


@pytest.fixture(scope="module")
def world_t4():
    return build_world(TerminalFeeds(simulate("T4", 42), 42))


def _context(seed: int = 42) -> LegacyContext:
    from rng import derive

    return LegacyContext(seed, "T4", derive(seed, "T4", "legacy"))


def test_world_is_the_true_state(world_t4):
    assert world_t4.terminal == "T4" and world_t4.capacity_teu == 9000
    assert len(world_t4.yard_end_of_day) == C.PERIOD_DAYS
    assert all(m.call_code is not None for m in world_t4.moves if m.category in C.QUAY_CATEGORIES)
    assert all(m.started_at is None or m.started_at.tzinfo is not None for m in world_t4.moves)
    p_end = datetime(2026, 11, 30, 23, tzinfo=timezone.utc)
    assert all(c.departed_at is None or c.departed_at < p_end for c in world_t4.vessel_calls)


def test_headers_follow_the_spec():
    for extract, header in HEADERS.items():
        assert render_extract(extract, []).decode("utf-8") == header + "\n"


def test_fake_module_passes_and_is_written_in_the_common_format(world_t4):
    output = fake_legacy.build_extracts(world_t4, _context())
    validate_extracts(output, "T4", C.PERIOD_FIRST, C.PERIOD_LAST)
    text = render_extract("qc_productivity", output[(C.PERIOD_FIRST, "qc_productivity")]).decode("utf-8")
    assert text.splitlines()[1] == 'T4;01/10/2026;"X;1";Q1;1;1,50;0,67'
    berth = render_extract("berth_time", output[(C.PERIOD_FIRST, "berth_time")]).decode("utf-8").splitlines()[1]
    assert berth.split(";")[3].count("/") == 2 and len(berth.split(";")[3]) == 16


@pytest.mark.parametrize("bad, message", [
    ({(date(2026, 10, 1), "inconnu"): []}, "extrait inconnu"),
    ({(date(2026, 9, 30), "moves_daily"): []}, "hors période"),
    ({(date(2026, 10, 1), "moves_daily"): [("T4", date(2026, 10, 1), "Chargement")]}, "tuple de 4"),
    ({(date(2026, 10, 1), "moves_daily"): [("T1", date(2026, 10, 1), "Chargement", 1)]}, "terminal"),
    ({(date(2026, 10, 1), "moves_daily"): [("T4", date(2026, 10, 1), "LOAD", 1)]}, "hors de"),
    ({(date(2026, 10, 1), "moves_daily"): [("T4", "2026-10-01", "Chargement", 1)]}, "date attendue"),
    ({(date(2026, 10, 1), "yard_occupancy"): [("T4", date(2026, 10, 1), 10.5, 9000, Decimal("1.0"))]},
     "Decimal attendu"),
    ({(date(2026, 10, 1), "yard_occupancy"): [("T4", date(2026, 10, 1), Decimal("1.234"), 9000,
                                                Decimal("1.0"))]}, "décimales"),
    ({(date(2026, 10, 1), "yard_occupancy"): [("T4", date(2026, 10, 1), Decimal("1.23"), 9000,
                                                Decimal("101.0"))]}, "supérieur"),
    ({(date(2026, 10, 1), "berth_time"): [("T4", date(2026, 10, 1), "E", datetime(2026, 10, 1, 8),
                                            datetime(2026, 10, 1, 20), Decimal("12"))]}, "sans fuseau"),
])
def test_validation_rejects_non_conforming_output(bad, message):
    with pytest.raises(LegacyInterfaceError, match=message):
        validate_extracts(bad, "T4", C.PERIOD_FIRST, C.PERIOD_LAST)


def test_generator_writes_every_extract_every_day(tmp_path):
    from generate import generate

    summary = generate(seed=42, days=2, output=tmp_path, legacy_builder=fake_legacy.build_extracts,
                       log=lambda *_: None)
    assert summary["legacy_files"] == 4 * 2 * len(EXTRACTS)
    folder = tmp_path / "legacy/terminal=T4/date=2026-10-02"
    names = sorted(p.name for p in folder.iterdir())
    assert names == sorted(f"T4_{e}_20261002.csv" for e in EXTRACTS)
    # Le 2 octobre, le faux module ne renvoie rien pour la disponibilité : en-tête seul.
    assert (folder / "T4_equipment_availability_20261002.csv").read_bytes() == \
        (HEADERS["equipment_availability"] + "\n").encode("utf-8")


def test_fake_module_is_deterministic(world_t4):
    first = fake_legacy.build_extracts(world_t4, _context())
    second = fake_legacy.build_extracts(world_t4, _context())
    assert first == second


# ---------------------------------------------------------------- vrai module, dès son arrivée
def _real_builder():
    builder = load_builder()
    if builder is None:
        pytest.skip("generator/legacy_quirks/ absent : tests d'interface du vrai module ignorés")
    return builder


def _digest(output) -> str:
    text = repr(sorted((key, rows) for key, rows in output.items()))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_real_module_respects_the_interface(world_t4):
    builder = _real_builder()
    output = builder(world_t4, _context())
    validate_extracts(output, "T4", C.PERIOD_FIRST, C.PERIOD_LAST)
    assert output, "le module ne renvoie aucun extrait"
    assert {extract for _day, extract in output} == set(EXTRACTS)


def test_real_module_is_deterministic(world_t4):
    builder = _real_builder()
    state = random.getstate()
    first = _digest(builder(world_t4, _context()))
    random.seed(12345)  # le module ne doit pas dépendre de l'aléa global
    second = _digest(builder(world_t4, _context()))
    random.setstate(state)
    assert first == second
