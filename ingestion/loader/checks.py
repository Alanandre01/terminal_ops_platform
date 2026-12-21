"""Contrôle d'un fichier contre son manifeste et contre l'accord (ADR 004, étape 2).

Le contrôle se fait sur les octets lus dans S3, c'est-à-dire ce que Snowflake chargera : taille,
SHA-256 calculé sur le contenu (jamais l'ETag, qui n'est pas un SHA-256), encodage, en-tête ou clés,
nombre de champs de chaque ligne, nombre de lignes. Chaque écart donne un `Finding` : un refus fait
refuser tout le dépôt, une alerte laisse charger.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass

from . import contract
from .deposit import ListedFile

REFUSE = "REFUSE"
ALERT = "ALERT"


@dataclass(frozen=True)
class Finding:
    level: str  # REFUSE ou ALERT
    file_name: str
    reason: str
    expected: str = ""
    observed: str = ""


@dataclass(frozen=True)
class FileCheck:
    listed: ListedFile
    rows_read: int | None
    findings: tuple[Finding, ...]

    @property
    def refused(self) -> bool:
        return any(f.level == REFUSE for f in self.findings)

    @property
    def alerts(self) -> tuple[Finding, ...]:
        return tuple(f for f in self.findings if f.level == ALERT)


def check_file(tos: str, listed: ListedFile, raw: bytes | None) -> FileCheck:
    """Contrôle complet d'un fichier. `raw` vaut None quand le fichier est absent de S3."""
    if raw is None:
        return FileCheck(listed, None, (Finding(REFUSE, listed.name, "fichier listé absent de landing/"),))

    findings: list[Finding] = []
    if len(raw) != listed.size_bytes:
        findings.append(Finding(REFUSE, listed.name, "taille différente du manifeste",
                                str(listed.size_bytes), str(len(raw))))
    digest = hashlib.sha256(raw).hexdigest()
    if digest != listed.sha256:
        findings.append(Finding(REFUSE, listed.name, "SHA-256 différent du manifeste", listed.sha256, digest))
    if raw.startswith(b"\xef\xbb\xbf"):
        findings.append(Finding(REFUSE, listed.name, "BOM présent", "UTF-8 sans BOM", "BOM UTF-8"))
    if b"\r\n" in raw:
        findings.append(Finding(REFUSE, listed.name, "fins de ligne CRLF", "LF", "CRLF"))

    if tos == "beta":
        rows, content = _read_jsonl(listed, raw)
    else:
        rows, content = _read_csv(tos, listed, raw)
    findings.extend(content)

    if rows is not None and rows != listed.row_count:
        findings.append(Finding(REFUSE, listed.name, "nombre de lignes différent du manifeste",
                                str(listed.row_count), str(rows)))
    return FileCheck(listed, rows, tuple(findings))


def header_findings(tos: str, feed: str, file_name: str, header: list[str]) -> list[Finding]:
    """Compare l'en-tête CSV à l'accord (section 8 : changements de format).

    - En-tête identique : rien.
    - Colonnes ajoutées en fin de ligne : alerte. Celles que la table connaît déjà
      (`contract.KNOWN_ADDED_COLUMNS`) doivent être à leur place, sinon elles se chargeraient
      dans la mauvaise colonne : refus.
    - Colonne supprimée, renommée ou déplacée : refus.
    """
    expected = list(contract.CSV_COLUMNS[(tos, feed)])
    if header == expected:
        return []
    if header[: len(expected)] != expected:
        return [Finding(REFUSE, file_name, "en-tête différent de l'accord (colonne supprimée, renommée ou déplacée)",
                        ",".join(expected), ",".join(header))]
    added = header[len(expected):]
    known = list(contract.KNOWN_ADDED_COLUMNS.get((tos, feed), ()))
    for position, (seen, wanted) in enumerate(zip(added, known), start=len(expected) + 1):
        if seen != wanted:
            return [Finding(REFUSE, file_name, f"colonne inattendue en position {position}", wanted, seen)]
    loaded = added[: len(known)]
    ignored = added[len(known):]
    message = "colonne ajoutée en fin de ligne sans préavis"
    if loaded:
        message += f" ; chargée : {', '.join(loaded)}"
    if ignored:
        message += f" ; ignorée au chargement : {', '.join(ignored)}"
    return [Finding(ALERT, file_name, message, ",".join(expected), ",".join(header))]


def _read_csv(tos: str, listed: ListedFile, raw: bytes) -> tuple[int | None, list[Finding]]:
    delimiter, encoding = contract.CSV_DIALECT[tos]
    try:
        text = raw.decode(encoding)
    except UnicodeDecodeError as error:
        return None, [Finding(REFUSE, listed.name, "encodage différent de l'accord", encoding, str(error)[:200])]

    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, quotechar='"')
    try:
        header = next(reader)
    except StopIteration:
        return None, [Finding(REFUSE, listed.name, "fichier vide : en-tête absent", "en-tête", "fichier vide")]
    except csv.Error as error:
        return None, [Finding(REFUSE, listed.name, "CSV illisible", "", str(error)[:200])]

    findings = header_findings(tos, listed.feed, listed.name, header)
    if any(f.level == REFUSE for f in findings):
        return None, findings

    # Chaque ligne doit avoir autant de champs que l'en-tête : un COPY INTO par position
    # ne le vérifie pas (ERROR_ON_COLUMN_COUNT_MISMATCH est ignoré avec une transformation).
    width = len(header)
    rows = 0
    try:
        for record in reader:
            rows += 1
            if len(record) != width:
                findings.append(Finding(REFUSE, listed.name, f"nombre de champs différent de l'en-tête, ligne de données {rows}",
                                        str(width), str(len(record))))
                break
    except csv.Error as error:
        return None, findings + [Finding(REFUSE, listed.name, "CSV illisible", "", str(error)[:200])]
    return rows, findings


def flatten_keys(value: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for key, item in value.items():
        name = f"{prefix}{key}"
        if isinstance(item, dict):
            keys |= flatten_keys(item, f"{name}.")
        else:
            keys.add(name)
    return keys


def _read_jsonl(listed: ListedFile, raw: bytes) -> tuple[int | None, list[Finding]]:
    try:
        text = raw.decode(contract.JSONL_ENCODING)
    except UnicodeDecodeError as error:
        return None, [Finding(REFUSE, listed.name, "encodage différent de l'accord", "utf-8", str(error)[:200])]

    expected = contract.BETA_KEYS[listed.feed]
    added: set[str] = set()
    rows = 0
    for line_number, line in enumerate(text.split("\n"), start=1):
        if not line:
            continue  # dernière fin de ligne ; un fichier sans donnée est vide
        rows += 1
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            return None, [Finding(REFUSE, listed.name, f"ligne {line_number} : JSON illisible", "", str(error)[:200])]
        if not isinstance(record, dict):
            return None, [Finding(REFUSE, listed.name, f"ligne {line_number} : objet JSON attendu", "objet",
                                  type(record).__name__)]
        keys = flatten_keys(record)
        missing = expected - keys
        if missing:
            return None, [Finding(REFUSE, listed.name, f"ligne {line_number} : clé supprimée ou renommée",
                                  ",".join(sorted(expected)), ",".join(sorted(keys)))]
        added |= keys - expected

    findings = []
    if added:
        findings.append(Finding(ALERT, listed.name, "clé JSON ajoutée sans préavis (conservée dans RECORD)",
                                "", ",".join(sorted(added))))
    return rows, findings
