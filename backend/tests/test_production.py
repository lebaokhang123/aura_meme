import os
from secrets import token_hex

import pytest

from app.config import ConfigurationError, load_settings
from app import production


@pytest.fixture
def secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(production, "SECRETS_DIR", tmp_path)

    def write(name, value):
        path = tmp_path / name
        path.write_text(value + "\n", encoding="utf-8")
        path.chmod(0o600)
        return path

    return write


def test_production_requires_explicit_mode(monkeypatch):
    monkeypatch.delenv("AURAMEME_RUNTIME", raising=False)
    assert not production.production_enabled()
    monkeypatch.setenv("AURAMEME_RUNTIME", "typo")
    with pytest.raises(ConfigurationError, match="AURAMEME_RUNTIME"):
        production.production_enabled()


@pytest.mark.parametrize("origin", [
    "http://aurameme.test", "https://aurameme.test:443", "https://127.0.0.1",
    "https://aurameme.test/", "https://user@aurameme.test", "https://aurameme.test?x=1",
])
def test_production_rejects_noncanonical_origin(monkeypatch, origin):
    monkeypatch.setenv("AURAMEME_PUBLIC_ORIGIN", origin)
    with pytest.raises(ConfigurationError, match="HTTPS DNS origin"):
        production.public_origin()


def test_production_auth_uses_mounted_key_and_explicit_origin(secrets, monkeypatch):
    key = token_hex(32)
    secrets("auth_signing_key", key)
    monkeypatch.setenv("AUTH_SIGNING_KEY", "ignored-environment-value-that-is-long-enough")
    monkeypatch.setenv("AUTH_ENVIRONMENT", "development")
    monkeypatch.setenv("AURAMEME_PUBLIC_ORIGIN", "https://aurameme.test:18443")
    settings = production.production_auth(production.public_origin())
    assert settings.auth_signing_key.get_secret_value() == key
    assert settings.auth_allowed_origins == ["https://aurameme.test:18443"]
    assert settings.auth_environment == "production"


@pytest.mark.parametrize("uri", [
    "postgresql+psycopg://aurameme_app:sensitive@database/aurameme_demo",
    "postgresql+psycopg://aurameme_migrator:sensitive@database/aurameme_prod",
    "postgresql+psycopg://aurameme_app:sensitive@database/aurameme_prod?dbname=aurameme_demo",
    "postgresql+psycopg://aurameme_app:sensitive@database/aurameme_prod?options=-csearch_path%3Dprivate",
])
def test_production_rejects_wrong_database_role_or_overrides_without_leaking_secrets(secrets, uri):
    secrets("database_url", uri)
    with pytest.raises(ConfigurationError, match="aurameme_prod") as error:
        production.database_settings()
    assert "sensitive" not in str(error.value)


def test_runtime_and_migrator_require_separate_files(secrets):
    secrets("database_url", "postgresql+psycopg://aurameme_app:synthetic@database/aurameme_prod")
    assert production.database_settings()
    with pytest.raises(ConfigurationError, match="migration_db_url"):
        production.database_settings(production.MIGRATION_ROLE)
    secrets("migration_db_url", "postgresql+psycopg://aurameme_migrator:synthetic@database/aurameme_prod")
    assert production.database_settings(production.MIGRATION_ROLE)


@pytest.mark.skipif(os.name == "nt", reason="Linux enforces the mounted secret POSIX mode")
def test_production_refuses_group_or_world_readable_secrets(secrets):
    path = secrets("auth_signing_key", token_hex(32))
    path.chmod(0o644)
    with pytest.raises(ConfigurationError, match="readable and private"):
        production.production_auth("https://aurameme.test")

@pytest.mark.parametrize("database", ["aurameme_prod", "aurameme_qa?dbname=aurameme_prod"])
def test_legacy_settings_refuse_production_target(monkeypatch, database):
    monkeypatch.setenv("DATABASE_URL", f"postgresql+psycopg://local:synthetic@database/{database}")
    with pytest.raises(ConfigurationError, match="explicit production runtime"):
        load_settings(env_file=None)
