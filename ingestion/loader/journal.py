"""Statuts et lignes de `TOP_RAW.INGESTION.LOAD_LOG` : une ligne par fichier listé et par tentative."""

from __future__ import annotations

from dataclasses import dataclass

LOADED = "LOADED"
REFUSED = "REFUSED"  # dépôt non conforme : définitif, une nouvelle version doit être déposée
FAILED = "FAILED"  # échec de la plateforme : le dépôt sera retenté au run suivant


@dataclass(frozen=True)
class LogRow:
    file_name: str
    feed: str | None
    status: str
    reason: str = ""
    expected: str = ""
    observed: str = ""
    rows_expected: int | None = None
    rows_loaded: int | None = None
    alert: str = ""


class LoadMismatch(RuntimeError):
    """Les lignes chargées ne correspondent pas au manifeste : le dépôt est annulé."""

    def __init__(self, rows: list[LogRow]):
        super().__init__("lignes chargées différentes du manifeste")
        self.rows = rows
