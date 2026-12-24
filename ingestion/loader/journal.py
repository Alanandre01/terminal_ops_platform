"""Statuts et lignes de `TOP_RAW.INGESTION.LOAD_LOG` : une ligne par fichier listé et par tentative."""

from __future__ import annotations

from dataclasses import dataclass

LOADED = "LOADED"
REFUSED = "REFUSED"  # dépôt non conforme : définitif, une nouvelle version doit être déposée
FAILED = "FAILED"  # échec de la plateforme : le dépôt sera retenté au run suivant
RELOADED = "RELOADED"  # rechargement explicite réussi : les lignes du dépôt ont été remplacées
RELOAD_FAILED = "RELOAD_FAILED"  # rechargement annulé : l'état d'avant est intact

# Les données d'un dépôt sont dans TOP_RAW dès qu'un de ces statuts existe pour son manifeste, quel que
# soit le statut le plus récent : un RELOAD_FAILED suit un ROLLBACK et ne retire rien.
IN_PLACE = (LOADED, RELOADED)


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
    rows_deleted: int | None = None  # rechargement seulement ; pas une colonne de LOAD_LOG


class LoadMismatch(RuntimeError):
    """Les lignes chargées ne correspondent pas au manifeste : le dépôt est annulé."""

    def __init__(self, rows: list[LogRow]):
        super().__init__("lignes chargées différentes du manifeste")
        self.rows = rows
