"""Réglages du chargeur, lus dans l'environnement ou dans le `.env` du poste (jamais affichés).

L'utilisateur de service a ses propres noms de variables (`TOP_SERVICE_*`, décision 13 du J6) :
`SNOWFLAKE_USER` et la clé de dbt désignent ton utilisateur sur le poste, et ne sont jamais lus ici.
Le rôle, le warehouse et la base sont fixés par Terraform : ce sont des constantes, pas des réglages.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_BUCKET = "ostrea-terminals-data"
LANDING_PREFIX = "landing/"

LOADER_ROLE = "TOP_LOADER"
WAREHOUSE = "TOP_WH"
DATABASE = "TOP_RAW"

# Compte partagé avec dbt (même compte, autre utilisateur), puis identité du service.
SNOWFLAKE_KEYS = ("SNOWFLAKE_ACCOUNT", "TOP_SERVICE_USER", "TOP_SERVICE_PRIVATE_KEY_PATH")
AWS_KEYS = ("AWS_PROFILE", "AWS_REGION")


class SettingsError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    account: str | None
    service_user: str | None
    private_key_path: Path | None
    aws_profile: str
    aws_region: str
    bucket: str = DATA_BUCKET


def shadowed_keys(env_file: Path, keys: tuple[str, ...]) -> list[str]:
    """Noms dont la valeur de l'environnement du poste diffère de celle du `.env`.

    `load_dotenv(override=False)` laisse la variable du poste l'emporter, sans le dire. Seuls les
    noms présents des deux côtés comptent : Airflow et la CI n'ont pas de `.env`, et un `.env` sans
    variable du poste n'a rien à comparer. Les valeurs ne sont jamais citées.
    """
    from_file = dotenv_values(env_file)
    return [key for key in keys if from_file.get(key) and os.environ.get(key) and from_file[key] != os.environ[key]]


def load(need_snowflake: bool = True) -> Settings:
    """Lit les variables utiles à la commande ; en cas d'absence ou de conflit, ne cite que leurs noms."""
    env_file = REPO_ROOT / ".env"
    wanted = AWS_KEYS + (SNOWFLAKE_KEYS if need_snowflake else ())
    shadowed = shadowed_keys(env_file, wanted)
    if shadowed:
        raise SettingsError(
            f"l'environnement du poste et le .env donnent des valeurs différentes pour : {', '.join(shadowed)}. "
            f"Retire la variable de la session (Remove-Item Env:<NOM>) ou aligne le .env."
        )
    load_dotenv(env_file, override=False)
    missing = [key for key in wanted if not os.environ.get(key)]
    if missing:
        raise SettingsError(f"variables absentes du .env ou de l'environnement : {', '.join(missing)}")

    account = user = key_path = None
    if need_snowflake:
        account, user = os.environ["SNOWFLAKE_ACCOUNT"], os.environ["TOP_SERVICE_USER"]
        key_path = Path(os.environ["TOP_SERVICE_PRIVATE_KEY_PATH"]).expanduser()
        if not key_path.is_file():
            raise SettingsError("TOP_SERVICE_PRIVATE_KEY_PATH ne désigne pas un fichier existant")
    return Settings(account, user, key_path, os.environ["AWS_PROFILE"], os.environ["AWS_REGION"])
