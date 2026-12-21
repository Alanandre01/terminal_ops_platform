"""Manifestes : lecture, cohérence avec leur emplacement, liste des fichiers à contrôler.

Chemin d'un fichier, relatif à `landing/` (accord, section 3) :
`tos=<tos>/terminal=<terminal>/date=<AAAA-MM-JJ>/<terminal>_<flux>_<AAAAMMJJ>_v<NN>.<extension>`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime

from . import contract
from .schedule import parse_utc

MANIFEST_PATH = re.compile(
    r"^tos=(?P<tos>alpha|beta|gamma)/terminal=(?P<terminal>T\d)/date=(?P<date>\d{4}-\d{2}-\d{2})/"
    r"(?P=terminal)_manifest_(?P<compact>\d{8})_v(?P<version>\d{2})\.json$"
)
FILE_NAME = re.compile(
    r"^(?P<terminal>T\d)_(?P<feed>[a-z_]+)_(?P<compact>\d{8})_v(?P<version>\d{2})\.(?P<ext>csv|jsonl)$"
)

REQUIRED_KEYS = ("tos", "terminal", "business_date", "version", "deposited_at_utc", "files")
REQUIRED_FILE_KEYS = ("name", "feed", "row_count", "size_bytes", "sha256")


class ManifestError(ValueError):
    """Manifeste illisible ou incohérent : le dépôt entier est refusé."""

    def __init__(self, reason: str, expected: str = "", observed: str = ""):
        super().__init__(reason)
        self.reason = reason
        self.expected = expected
        self.observed = observed


@dataclass(frozen=True)
class ListedFile:
    name: str
    feed: str
    row_count: int
    size_bytes: int
    sha256: str
    path: str  # relatif à landing/


@dataclass(frozen=True)
class ManifestRef:
    """Ce que l'emplacement d'un manifeste dit de lui, avant de le lire."""

    path: str  # relatif à landing/
    tos: str
    terminal: str
    business_date: date
    version: int

    @property
    def directory(self) -> str:
        return self.path.rsplit("/", 1)[0]

    @property
    def sort_key(self) -> tuple:
        return (self.business_date, self.terminal, self.version)


@dataclass(frozen=True)
class Deposit:
    ref: ManifestRef
    deposited_at_utc: datetime
    files: tuple[ListedFile, ...] = field(default_factory=tuple)


def parse_manifest_path(path: str) -> ManifestRef | None:
    """Reconnaît un manifeste par son chemin relatif à `landing/`. Renvoie None pour un autre fichier."""
    match = MANIFEST_PATH.match(path)
    if not match:
        return None
    business_date = date.fromisoformat(match["date"])
    if match["compact"] != business_date.strftime("%Y%m%d"):
        return None
    if contract.TOS_OF_TERMINAL.get(match["terminal"]) != match["tos"]:
        return None
    return ManifestRef(path, match["tos"], match["terminal"], business_date, int(match["version"]))


def read_deposit(ref: ManifestRef, raw: bytes) -> Deposit:
    """Lit un manifeste et vérifie qu'il est cohérent avec son emplacement et avec l'accord.

    Lève `ManifestError` au premier écart : un manifeste incohérent fait refuser tout le dépôt.
    """
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ManifestError("manifeste illisible (JSON UTF-8 attendu)", observed=str(error)[:200]) from error
    if not isinstance(data, dict):
        raise ManifestError("manifeste illisible", expected="objet JSON", observed=type(data).__name__)

    missing = [key for key in REQUIRED_KEYS if key not in data]
    if missing:
        raise ManifestError("clé absente du manifeste", expected=", ".join(REQUIRED_KEYS), observed=", ".join(missing))

    _same("tos", ref.tos, data["tos"])
    _same("terminal", ref.terminal, data["terminal"])
    _same("business_date", ref.business_date.isoformat(), data["business_date"])
    _same("version", str(ref.version), str(data["version"]))
    try:
        deposited_at = parse_utc(str(data["deposited_at_utc"]))
    except ValueError as error:
        raise ManifestError("deposited_at_utc illisible", expected="AAAA-MM-JJTHH:MM:SSZ",
                            observed=str(data["deposited_at_utc"])) from error

    if not isinstance(data["files"], list) or not data["files"]:
        raise ManifestError("liste de fichiers vide ou invalide", expected="au moins un fichier",
                            observed=str(data["files"])[:200])

    files = tuple(_listed_file(ref, item) for item in data["files"])
    feeds = [f.feed for f in files]
    duplicates = sorted({f for f in feeds if feeds.count(f) > 1})
    if duplicates:
        raise ManifestError("flux listé plusieurs fois", observed=", ".join(duplicates))
    if contract.INITIAL_STOCK in feeds and ref.business_date != contract.INITIAL_STOCK_DATE:
        raise ManifestError("stock initial hors de la première journée",
                            expected=contract.INITIAL_STOCK_DATE.isoformat(), observed=ref.business_date.isoformat())
    if ref.version == 1:
        expected = contract.expected_feeds(ref.business_date)
        absent = [f for f in expected if f not in feeds]
        if absent:
            raise ManifestError("dépôt v01 incomplet", expected=", ".join(expected), observed=", ".join(feeds))

    return Deposit(ref, deposited_at, files)


def _same(key: str, expected: str, observed: object) -> None:
    if str(observed) != expected:
        raise ManifestError(f"{key} du manifeste différent de son emplacement", expected=expected, observed=str(observed))


def _listed_file(ref: ManifestRef, item: object) -> ListedFile:
    if not isinstance(item, dict) or any(key not in item for key in REQUIRED_FILE_KEYS):
        raise ManifestError("entrée de fichier incomplète", expected=", ".join(REQUIRED_FILE_KEYS), observed=str(item)[:200])
    name = str(item["name"])
    match = FILE_NAME.match(name)
    expected_ext = contract.EXTENSION[ref.tos]
    if (
        not match
        or match["terminal"] != ref.terminal
        or match["compact"] != ref.business_date.strftime("%Y%m%d")
        or int(match["version"]) != ref.version
        or match["ext"] != expected_ext
    ):
        expected = f"{ref.terminal}_<flux>_{ref.business_date:%Y%m%d}_v{ref.version:02d}.{expected_ext}"
        raise ManifestError("nom de fichier non conforme", expected=expected, observed=name)
    feed = match["feed"]
    if feed not in contract.FEEDS or str(item["feed"]) != feed:
        raise ManifestError("flux inconnu ou différent du nom de fichier", expected=feed, observed=str(item["feed"]))
    try:
        row_count, size_bytes = int(item["row_count"]), int(item["size_bytes"])
    except (TypeError, ValueError) as error:
        raise ManifestError("row_count ou size_bytes non entier", observed=str(item)[:200]) from error
    sha256 = str(item["sha256"]).lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ManifestError("sha256 non conforme", expected="64 caractères hexadécimaux", observed=sha256[:80])
    return ListedFile(name, feed, row_count, size_bytes, sha256, f"{ref.directory}/{name}")
