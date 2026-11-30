"""Explicit, file-backed settings for the opt-in production runtime."""
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from alembic.config import Config
from alembic.script import ScriptDirectory
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.config import AuthSettings, ConfigurationError, Settings

PRODUCTION_DATABASE = "aurameme_prod"
APP_ROLE = "aurameme_app"
MIGRATION_ROLE = "aurameme_migrator"
SECRETS_DIR = Path("/run/secrets")


def production_enabled() -> bool:
    mode = os.environ.get("AURAMEME_RUNTIME", "local")
    if mode not in {"local", "production"}:
        raise ConfigurationError("AURAMEME_RUNTIME must be local or production.")
    return mode == "production"


def read_secret(name: str) -> str:
    path = SECRETS_DIR / name
    try:
        if os.name != "nt" and path.stat().st_mode & 0o077:
            raise OSError("Secret must be private.")
        with path.open(encoding="utf-8") as stream:
            value = stream.read(4097).rstrip("\n")
    except (OSError, UnicodeError):
        raise ConfigurationError(f"Production secret {name} must be readable and private.") from None
    if not value or len(value) > 4096 or any(ord(char) < 32 for char in value):
        raise ConfigurationError(f"Invalid production secret {name}.")
    return value


def database_settings(role: str = APP_ROLE) -> Settings:
    name = "migration_db_url" if role == MIGRATION_ROLE else "database_url"
    try:
        settings = Settings(_env_file=None, database_url=read_secret(name))
        url = make_url(settings.database_url.get_secret_value())
        if (url.database == PRODUCTION_DATABASE and url.username == role and url.password
                and set(url.query) <= {"sslmode", "sslrootcert"}
                and ("sslmode" not in url.query or url.query["sslmode"] in {"require", "verify-ca", "verify-full"})):
            return settings
    except (ValidationError, ValueError):
        pass
    raise ConfigurationError(f"Production secret {name} must target {PRODUCTION_DATABASE} as {role}.") from None


def public_origin() -> str:
    origin = os.environ.get("AURAMEME_PUBLIC_ORIGIN", "")
    try:
        url = urlsplit(origin)
        hostname = url.hostname or ""
        port = url.port
        labels = hostname.split(".")
        authority = hostname if port is None else f"{hostname}:{port}"
        if (len(labels) >= 2 and len(hostname) <= 253 and all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
                and not labels[-1].isdigit() and (port is None or (1 <= port <= 65535 and port != 443))
                and origin == f"https://{authority}"):
            return origin
    except ValueError:
        pass
    raise ConfigurationError("AURAMEME_PUBLIC_ORIGIN must be one canonical HTTPS DNS origin.")


def production_auth(origin: str) -> AuthSettings:
    signing_key = read_secret("auth_signing_key")
    if not re.fullmatch(r"[0-9a-f]{64}", signing_key) or len(set(signing_key)) < 8:
        raise ConfigurationError("Production auth_signing_key requires 32 random bytes in lowercase hex.")
    return AuthSettings(_env_file=None, auth_signing_key=signing_key,
                        auth_environment="production", auth_allowed_origins=[origin])


def check_database_identity(connection, role: str) -> None:
    identity = connection.execute(text("""
        SELECT current_database(), current_schema(), current_user,
               rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls,
               has_schema_privilege(current_user, 'public', 'CREATE')
        FROM pg_roles WHERE rolname = current_user
    """)).one()
    if tuple(identity) != (PRODUCTION_DATABASE, "public", role, False, role == MIGRATION_ROLE):
        raise ConfigurationError("Production PostgreSQL database, schema, role or privileges do not match.")


def migration_heads() -> set[str]:
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    return set(ScriptDirectory.from_config(config).get_heads())
