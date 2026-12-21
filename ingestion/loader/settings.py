"""Réglages du chargeur, lus dans l'environnement ou dans le `.env` du poste (jamais affichés)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_BUCKET = "ostrea-terminals-data"
LANDING_PREFIX = "landing/"
LOADER_ROLE = "TOP_LOADER"

SNOWFLAKE_KEYS = (
    "SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PRIVATE_KEY_PATH", "SNOWFLAKE_ROLE",
    "SNOWFLAKE_WAREHOUSE", "SNOWFLAKE_DATABASE",
)
AWS_KEYS = ("AWS_PROFILE", "AWS_REGION")


class SettingsError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    snowflake: dict[str, str]
    aws_profile: str
    aws_region: str
    bucket: str = DATA_BUCKET


def load(need_snowflake: bool = True) -> Settings:
    """Lit les variables ; en cas d'absence, ne cite que leurs noms."""
    load_dotenv(REPO_ROOT / ".env", override=False)
    wanted = AWS_KEYS + (SNOWFLAKE_KEYS if need_snowflake else ())
    missing = [key for key in wanted if not os.environ.get(key)]
    if missing:
        raise SettingsError(f"variables absentes du .env ou de l'environnement : {', '.join(missing)}")
    snowflake = {key: os.environ[key] for key in SNOWFLAKE_KEYS if key in os.environ}
    if need_snowflake:
        if snowflake["SNOWFLAKE_ROLE"].upper() != LOADER_ROLE:
            raise SettingsError(f"SNOWFLAKE_ROLE doit valoir {LOADER_ROLE} pour le chargement")
        if not Path(snowflake["SNOWFLAKE_PRIVATE_KEY_PATH"]).expanduser().is_file():
            raise SettingsError("SNOWFLAKE_PRIVATE_KEY_PATH ne désigne pas un fichier existant")
    return Settings(snowflake, os.environ["AWS_PROFILE"], os.environ["AWS_REGION"])
