"""Fixtures partagées : une génération complète des 61 journées, relue une seule fois par session."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

import config as C
from generate import generate
from tests.landing_reader import load_terminal

SEED = 42


def _quiet(*_args, **_kwargs) -> None:
    return None


@pytest.fixture(scope="session")
def run_a(tmp_path_factory) -> Path:
    output = tmp_path_factory.mktemp("run_a")
    generate(seed=SEED, output=output, log=_quiet)
    return output


@pytest.fixture(scope="session")
def run_b(tmp_path_factory) -> Path:
    output = tmp_path_factory.mktemp("run_b")
    generate(seed=SEED, output=output, log=_quiet)
    return output


@pytest.fixture(scope="session")
def landing(run_a):
    return {terminal: load_terminal(run_a, terminal) for terminal in C.TERMINALS}


@pytest.fixture(scope="session")
def anomalies(run_a) -> list[dict]:
    with open(run_a / "_truth" / "anomalies.csv", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))
