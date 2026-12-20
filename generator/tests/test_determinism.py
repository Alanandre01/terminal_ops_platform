"""Critère 1 de l'issue n° 8 : même --seed, mêmes sommes SHA-256."""

import hashlib
from pathlib import Path


def _hashes(root: Path) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.rglob("*")) if path.is_file()}


def test_same_seed_gives_identical_files(run_a, run_b):
    first, second = _hashes(run_a), _hashes(run_b)
    assert len(first) > 1400
    assert first.keys() == second.keys()
    different = [name for name in first if first[name] != second[name]]
    assert different == []


def test_days_option_writes_a_prefix_of_the_full_run(run_a, tmp_path):
    from generate import generate

    generate(seed=42, days=3, output=tmp_path, log=lambda *_: None)
    short = {k: v for k, v in _hashes(tmp_path).items() if k.startswith("landing/")}
    full = _hashes(run_a)
    assert short
    assert all(full[name] == digest for name, digest in short.items())
