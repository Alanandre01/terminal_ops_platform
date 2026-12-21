"""Plan du dépôt dans S3 : fichiers listés d'abord, manifeste en dernier, rien d'autre."""

from pathlib import Path

from loader_fixtures import alpha_deposit

from ingestion.upload_landing import plan


def write_store(root: Path, store: dict[str, bytes]) -> None:
    for path, raw in store.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)


def test_manifest_comes_last_and_unlisted_files_are_reported(tmp_path):
    store = {}
    manifest = alpha_deposit("T1", "2026-10-05", 1, "2026-10-06T00:30:00Z", store)
    store["tos=alpha/terminal=T1/date=2026-10-05/notes.txt"] = b"x"
    write_store(tmp_path, store)
    groups, unlisted = plan(tmp_path)
    [group] = groups
    assert group[-1].path == manifest and len(group) == 6
    assert unlisted == ["tos=alpha/terminal=T1/date=2026-10-05/notes.txt"]
