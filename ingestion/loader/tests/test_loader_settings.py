"""Réglages du chargeur : une variable Snowflake du poste ne doit pas écraser le `.env` en silence."""

import pytest

from ingestion.loader import settings

ENV_FILE_VALUES = {
    "SNOWFLAKE_ACCOUNT": "org-compte",
    "SNOWFLAKE_USER": "TOP_SERVICE",
    "SNOWFLAKE_ROLE": "TOP_LOADER",
    "SNOWFLAKE_WAREHOUSE": "TOP_WH",
    "SNOWFLAKE_DATABASE": "TOP_RAW",
    "AWS_PROFILE": "default",
    "AWS_REGION": "eu-west-1",
}


@pytest.fixture
def workstation(tmp_path, monkeypatch):
    """Un faux dépôt avec son `.env`, et un environnement identique au `.env` (setenv sur chaque clé,
    pour que monkeypatch restaure aussi ce que `load_dotenv` pourrait ajouter)."""
    key = tmp_path / "rsa_key.p8"
    key.write_text("pas une vraie clé", encoding="utf-8")
    values = {**ENV_FILE_VALUES, "SNOWFLAKE_PRIVATE_KEY_PATH": str(key)}
    (tmp_path / ".env").write_text(
        "".join(f"{name}={value}\n" for name, value in values.items()), encoding="utf-8"
    )
    monkeypatch.setattr(settings, "REPO_ROOT", tmp_path)
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def test_matching_environment_and_env_file_load(workstation):
    loaded = settings.load()
    assert loaded.snowflake["SNOWFLAKE_USER"] == "TOP_SERVICE"


def test_environment_user_different_from_env_file_is_refused_by_name_only(workstation):
    workstation.setenv("SNOWFLAKE_USER", "AUTRE_UTILISATEUR")
    with pytest.raises(settings.SettingsError) as error:
        settings.load()
    message = str(error.value)
    assert "SNOWFLAKE_USER" in message
    assert "AUTRE_UTILISATEUR" not in message
    assert "TOP_SERVICE" not in message


def test_every_conflicting_name_is_listed(workstation):
    workstation.setenv("SNOWFLAKE_USER", "AUTRE")
    workstation.setenv("SNOWFLAKE_WAREHOUSE", "AUTRE_WH")
    with pytest.raises(settings.SettingsError) as error:
        settings.load()
    assert "SNOWFLAKE_USER" in str(error.value)
    assert "SNOWFLAKE_WAREHOUSE" in str(error.value)


def test_conflict_is_ignored_when_snowflake_is_not_needed(workstation):
    workstation.setenv("SNOWFLAKE_USER", "AUTRE_UTILISATEUR")
    assert settings.load(need_snowflake=False).aws_region == "eu-west-1"


def test_variable_absent_from_env_file_is_not_a_conflict(workstation, tmp_path):
    (tmp_path / ".env").write_text("AWS_PROFILE=default\nAWS_REGION=eu-west-1\n", encoding="utf-8")
    assert settings.load().snowflake["SNOWFLAKE_USER"] == "TOP_SERVICE"
