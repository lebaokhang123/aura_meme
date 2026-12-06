from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
PRODUCTION_DATABASE = "aurameme_prod"


class ConfigurationError(RuntimeError):
    """Invalid backend configuration, safe to display without its values."""


class MediaSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)
    media_storage_root: Path = ENV_FILE.parent / ".local" / "media"

    @field_validator("media_storage_root")
    @classmethod
    def private_absolute_root(cls, value):
        project = ENV_FILE.parent.parent
        if (not value.is_absolute() or ".." in value.parts or value == Path(value.anchor)
                or any(part.lower() in {"public", "static", "wwwroot"} for part in value.parts)
                or value == project or value in project.parents
                or value == ENV_FILE.parent or value.is_relative_to(project / "frontend")):
            raise ValueError("MEDIA_STORAGE_ROOT must be an absolute, dedicated private directory.")
        return value


class CatalogSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)
    catalog_storage_root: Path = ENV_FILE.parent / ".local" / "catalog"

    @field_validator("catalog_storage_root")
    @classmethod
    def dedicated_absolute_root(cls, value):
        return MediaSettings.private_absolute_root(value)


class VaultSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)
    vault_runtime_enabled: bool = False


class PremiumSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)
    premium_sandbox_enabled: bool = True
    premium_showcase_simulation_enabled: bool = False
    premium_showcase_allowed_users: str = ""
    vnpay_tmn_code: str | None = None
    vnpay_hash_secret: SecretStr | None = None
    vnpay_payment_url: str = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"
    vnpay_return_url: str = "http://127.0.0.1:5173/premium"
    vnpay_price_plus_vnd: int = Field(default=130000, ge=1000)
    vnpay_price_prime_vnd: int = Field(default=1250000, ge=1000)
    vnpay_pricing_approved: bool = False
    paypal_mode: Literal["sandbox", "live"] = "sandbox"
    paypal_client_id: str | None = None
    paypal_client_secret: SecretStr | None = None
    paypal_merchant_id: str | None = None
    paypal_webhook_id: str | None = None
    paypal_return_url: str = "http://localhost:5173/premium/checkout"
    paypal_cancel_url: str = "http://localhost:5173/premium"


class GoogleAuthSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)
    google_client_id: str | None = None
    google_allowed_issuers: list[str] = ["accounts.google.com", "https://accounts.google.com"]


class EmailSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)
    email_mode: Literal["disabled", "sandbox", "smtp"] = "disabled"
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    email_from_address: str | None = None
    email_from_name: str = "AuraMeme"
    email_domain_verified: bool = False
    email_reply_to: str | None = None
    email_admin_inbox: str | None = None
    app_public_url: str = "http://localhost:5173"
    email_verification_required: bool = False



class AuthSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", hide_input_in_errors=True)
    auth_signing_key: SecretStr
    auth_environment: Literal["development", "production"] = "production"
    auth_allowed_origins: list[str] = ["https://localhost:8000"]

    @model_validator(mode="after")
    def check_auth_security(self):
        key = self.auth_signing_key.get_secret_value()
        if len(key.encode()) < 32 or key.startswith("CHANGE_ME"):
            raise ValueError("AUTH_SIGNING_KEY must contain at least 32 random bytes.")
        if not self.auth_allowed_origins:
            raise ValueError("AUTH_ALLOWED_ORIGINS must not be empty.")
        for origin in self.auth_allowed_origins:
            parsed = urlsplit(origin)
            _ = parsed.port  # Validate the optional port as well as the hostname.
            if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                    or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment
                    or "*" in origin):
                raise ValueError("AUTH_ALLOWED_ORIGINS must contain exact HTTP(S) origins.")
            if self.auth_environment == "production" and parsed.scheme != "https":
                raise ValueError("Production authentication requires HTTPS origins.")
            if self.auth_environment == "development" and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
                raise ValueError("Development HTTP mode is restricted to loopback origins.")
        return self


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: SecretStr
    db_connect_timeout: int = Field(default=5, ge=1, le=30)

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
            valid = (
                url.drivername == "postgresql+psycopg"
                and bool(url.host and url.username and url.database)
                and (url.port is None or 1 <= url.port <= 65535)
            )
        except (ArgumentError, ValueError):
            valid = False
        if not valid:
            raise ValueError(
                "Use postgresql+psycopg://user[:password]@host[:port]/database"
            ) from None
        return value


def load_settings(env_file: Path | None = ENV_FILE) -> Settings:
    try:
        settings = Settings(_env_file=env_file)
        url = make_url(settings.database_url.get_secret_value())
        database_override = url.normalized_query.get("dbname", ())
        if url.database == PRODUCTION_DATABASE or PRODUCTION_DATABASE in database_override:
            raise ConfigurationError("Production database requires the explicit production runtime and mounted credentials.")
        return settings
    except ValidationError as error:
        fields = sorted({str(item["loc"][0]).upper() for item in error.errors()})
        raise ConfigurationError(
            "Invalid backend configuration: " + ", ".join(fields)
            + ". Set DATABASE_URL to postgresql+psycopg://user[:password]@host[:port]/database"
            + " and DB_CONNECT_TIMEOUT to an integer from 1 to 30 in backend/.env or environment."
        ) from None
    except OSError:
        raise ConfigurationError("Cannot read backend/.env; check file access.") from None
