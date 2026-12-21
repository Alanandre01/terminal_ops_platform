"""Dépose les fichiers du générateur dans `s3://ostrea-terminals-data/landing/` (joue l'équipe d'ingestion).

Règles de l'accord d'interface :
- un fichier déposé n'est jamais réécrit : chaque envoi porte `If-None-Match: *`, et S3 refuse
  (412) d'écrire une clé qui existe déjà. Le script vérifie alors que l'objet présent est identique ;
- le manifeste est déposé après les fichiers qu'il liste ;
- seuls les fichiers listés par un manifeste sont déposés (`_truth/` reste en local).

Les 61 journées peuvent être déposées en une fois (accord, section 10) : le chargeur ne voit un
dépôt qu'à son heure simulée (`deposited_at_utc`).

    python -m ingestion.upload_landing --dry-run
    python -m ingestion.upload_landing
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from ingestion.loader.deposit import parse_manifest_path
from ingestion.loader.settings import LANDING_PREFIX, REPO_ROOT

DEFAULT_SOURCE = REPO_ROOT / "generator" / "output" / "landing"
CONFLICT_RETRIES = 3


@dataclass(frozen=True)
class Upload:
    path: str  # relatif à landing/
    local: Path


def plan(source: Path) -> tuple[list[list[Upload]], list[str]]:
    """Un groupe par dépôt : les fichiers listés, puis le manifeste en dernier.

    Renvoie aussi les fichiers présents en local mais listés par aucun manifeste (non déposés).
    """
    groups: list[list[Upload]] = []
    listed: set[str] = set()
    manifests = sorted(p for p in source.rglob("*_manifest_*.json"))
    for manifest in manifests:
        path = manifest.relative_to(source).as_posix()
        ref = parse_manifest_path(path)
        if ref is None:
            raise ValueError(f"manifeste mal placé ou mal nommé : {path}")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        group = []
        for item in data["files"]:
            file_path = f"{ref.directory}/{item['name']}"
            local = source / file_path
            if not local.is_file():
                raise ValueError(f"{path} liste un fichier absent en local : {item['name']}")
            group.append(Upload(file_path, local))
            listed.add(file_path)
        group.append(Upload(path, manifest))
        listed.add(path)
        groups.append(group)
    unlisted = sorted(
        p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()
        and p.relative_to(source).as_posix() not in listed
    )
    return groups, unlisted


def upload_group(s3, bucket: str, group: list[Upload]) -> list[tuple[str, str]]:
    """Dépose un dépôt dans l'ordre. Renvoie (chemin, résultat) ; s'arrête à la première erreur."""
    from botocore.exceptions import ClientError

    results = []
    for item in group:
        body = item.local.read_bytes()
        key = LANDING_PREFIX + item.path
        for attempt in range(1, CONFLICT_RETRIES + 1):
            try:
                s3.put_object(Bucket=bucket, Key=key, Body=body, IfNoneMatch="*")
                results.append((item.path, "déposé"))
                break
            except ClientError as error:
                code = error.response.get("Error", {}).get("Code", "")
                status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
                if status == 412 or code == "PreconditionFailed":
                    # Déposé en une seule partie : l'ETag est le MD5 du contenu.
                    head = s3.head_object(Bucket=bucket, Key=key)
                    same = head["ETag"].strip('"') == hashlib.md5(body).hexdigest()
                    results.append((item.path, "déjà présent, identique" if same else "ERREUR : déjà présent et différent"))
                    if not same:
                        return results
                    break
                if (status == 409 or code == "ConditionalRequestConflict") and attempt < CONFLICT_RETRIES:
                    time.sleep(attempt)
                    continue
                results.append((item.path, f"ERREUR : {code or status}"))
                return results
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ingestion.upload_landing", description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="dossier landing/ local du générateur")
    parser.add_argument("--dry-run", action="store_true", help="affiche le plan sans rien déposer")
    parser.add_argument("--workers", type=int, default=8, help="dépôts envoyés en parallèle")
    args = parser.parse_args(argv)

    groups, unlisted = plan(args.source)
    files = sum(len(g) for g in groups)
    print(f"{len(groups)} dépôts, {files} fichiers à déposer ; {len(unlisted)} fichier(s) listé(s) par aucun manifeste")
    for path in unlisted[:20]:
        print(f"  non listé, non déposé : {path}")
    if args.dry_run:
        return 0

    from ingestion.loader import settings as settings_module
    import boto3

    try:
        conf = settings_module.load(need_snowflake=False)
    except settings_module.SettingsError as error:
        print(f"Configuration : {error}", file=sys.stderr)
        return 2
    s3 = boto3.Session(profile_name=conf.aws_profile, region_name=conf.aws_region).client("s3")

    counts: dict[str, int] = {}
    errors: list[tuple[str, str]] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for results in pool.map(lambda g: upload_group(s3, conf.bucket, g), groups):
            for path, result in results:
                kind = "erreur" if result.startswith("ERREUR") else result
                counts[kind] = counts.get(kind, 0) + 1
                if kind == "erreur":
                    errors.append((path, result))
    print(", ".join(f"{k} : {v}" for k, v in sorted(counts.items())))
    for path, result in errors:
        print(f"  {path} : {result}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
