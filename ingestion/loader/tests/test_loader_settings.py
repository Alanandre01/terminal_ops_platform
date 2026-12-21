"""Réglages du chargeur : variables propres au service, et aucune variable du poste qui écrase le `.env` en silence."""

import pytest

from ingestion.loader import settings

ENV_FILE_VALUES = {
    "SNOWFLAKE_ACCOUNT": "org-compte",
    "TOP_SERVICE_USER": "TOP_SERVICE",
    "AWS_PROFILE": "default",
    "AWS_REGION": "eu-west-1",
}


@pytest.fixture
def workstation(tmp_path, monkeypatch):
    """Un faux dépôt avec son `.env`, et un environnement identique au `.env` (setenv sur chaque clé,
    pour que monkeypatch restaure aussi ce que `load_dotenv` pourrait ajouter)."""
    key = tmp_path / "rsa_key.p8"
    key.write_text("pas une vraie clé", encoding="utf-8")
    values = {**ENV_FILE_VALUES, "TOP_SERVICE_PRIVATE_KEY_PATH": str(key)}
    (tmp_path / ".env").write_text("".join(f"{name}={value}\n" for name, value in values.items()), encoding="utf-8")
    monkeypatch.setattr(settings, "REPO_ROOT", tmp_path)
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def test_matching_environment_and_env_file_load(workstation):
    loaded = settings.load()
    assert (loaded.account, loaded.service_user, loaded.aws_region) == ("org-compte", "TOP_SERVICE", "eu-west-1")


def test_personal_snowflake_user_on_the_workstation_is_ignored(workstation):
    # Ton utilisateur pour dbt : le chargeur ne lit jamais SNOWFLAKE_USER.
    workstation.setenv("SNOWFLAKE_USER", "MON_UTILISATEUR")
    workstation.setenv("SNOWFLAKE_PRIVATE_KEY_PATH", "cle_dbt.p8")
    assert settings.load().service_user == "TOP_SERVICE"


def test_shared_name_different_from_env_file_is_refused_by_name_only(workstation):
    workstation.setenv("SNOWFLAKE_ACCOUNT", "autre-compte")
    with pytest.raises(settings.SettingsError) as error:
        settings.load()
    message = str(error.value)
    assert "SNOWFLAKE_ACCOUNT" in message
    assert "autre-compte" not in message and "org-compte" not in message


def test_every_conflicting_name_is_listed_aws_included(workstation):
    workstation.setenv("SNOWFLAKE_ACCOUNT", "autre-compte")
    workstation.setenv("AWS_PROFILE", "autre-profil")
    with pytest.raises(settings.SettingsError) as error:
        settings.load()
    assert "SNOWFLAKE_ACCOUNT" in str(error.value) and "AWS_PROFILE" in str(error.value)


def test_snowflake_conflict_is_ignored_when_snowflake_is_not_needed(workstation):
    workstation.setenv("SNOWFLAKE_ACCOUNT", "autre-compte")
    assert settings.load(need_snowflake=False).aws_region == "eu-west-1"


def test_aws_conflict_is_refused_even_without_snowflake(workstation):
    workstation.setenv("AWS_REGION", "us-east-1")
    with pytest.raises(settings.SettingsError, match="AWS_REGION"):
        settings.load(need_snowflake=False)


def test_variable_absent_from_env_file_is_not_a_conflict(workstation, tmp_path):
    (tmp_path / ".env").write_text("AWS_PROFILE=default\nAWS_REGION=eu-west-1\n", encoding="utf-8")
    assert settings.load().service_user == "TOP_SERVICE"


def test_missing_service_key_file_is_named(workstation, tmp_path):
    workstation.setenv("TOP_SERVICE_PRIVATE_KEY_PATH", str(tmp_path / "absente.p8"))
    (tmp_path / ".env").write_text("", encoding="utf-8")
    with pytest.raises(settings.SettingsError, match="TOP_SERVICE_PRIVATE_KEY_PATH"):
        settings.load()
