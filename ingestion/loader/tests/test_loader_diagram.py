"""Le schéma de `TOP_RAW` montre toutes les tables du contrat, et le `.dot` versionné est à jour."""

import importlib.util
from pathlib import Path

from ingestion.loader import contract

SCRIPT = Path(__file__).resolve().parents[3] / "docs" / "diagrams" / "build_top_raw.py"


def load_builder():
    spec = importlib.util.spec_from_file_location("build_top_raw", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_diagram_shows_every_raw_table_and_column():
    dot = load_builder().build()
    for tos in ("alpha", "beta", "gamma"):
        assert f"cluster_{tos}" in dot
        for feed in contract.FEEDS:
            assert f'"{tos}_{feed}"' in dot
            for column in contract.loaded_columns(tos, feed):
                assert f">{column}<" in dot
    assert '"manifests"' in dot and '"load_log"' in dot


def test_committed_dot_matches_the_contract():
    assert (SCRIPT.parent / "top_raw.dot").read_text(encoding="utf-8") == load_builder().build()
