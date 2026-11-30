"""Explicit isolated targets; demo is pinned upgrade-only, development forbidden."""
import os

from alembic import context
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings, load_settings
from app.db import create_db_engine
from app.models import Base
from app.production import MIGRATION_ROLE, PRODUCTION_DATABASE, check_database_identity, database_settings, production_enabled

target = context.get_x_argument(as_dictionary=True).get("target", "test")
if target not in {"test", "e2e", "demo", "qa", "production"}:
    raise RuntimeError("Migration target must be test, e2e, demo, qa, or production; development is forbidden.")

if target == 'demo':
    from app.demo import DEMO_REVISION
    options = context.config.cmd_opts
    operation = getattr(options, 'cmd', (None,))[0]
    if (getattr(operation, '__name__', '') not in {'current', 'upgrade'}
            or (operation.__name__ == 'upgrade' and getattr(options, 'revision', None) not in {'head', DEMO_REVISION})):
        raise RuntimeError('Demo migrations allow only current or upgrade to ' + DEMO_REVISION + '.')
    from alembic.script import ScriptDirectory
    if ScriptDirectory.from_config(context.config).get_current_head() != DEMO_REVISION:
        raise RuntimeError('Demo requires reviewed migration head ' + DEMO_REVISION + '.')
if target == "production":
    options = context.config.cmd_opts
    operation = getattr(options, "cmd", (None,))[0]
    if (not production_enabled()
            or context.get_x_argument(as_dictionary=True).get("confirm") != PRODUCTION_DATABASE
            or getattr(operation, "__name__", "") not in {"current", "upgrade"}
            or (operation.__name__ == "upgrade" and getattr(options, "revision", None) != "head")):
        raise RuntimeError("Production requires runtime=production, confirm=aurameme_prod and current or upgrade head.")

database = PRODUCTION_DATABASE if target == "production" else "aurameme_" + target
variable = {"test": "TEST_DATABASE_URL", "e2e": "E2E_DATABASE_URL", "demo": "DEMO_DATABASE_URL", "qa": "DATABASE_URL", "production": None}[target]


def run_with_connection(connection):
    if target not in {'qa', 'production'} and make_url(load_settings().database_url.get_secret_value()).database == database:
        raise RuntimeError(f"Development DATABASE_URL must remain separate from {database}.")
    if connection.dialect.name != "postgresql":
        raise RuntimeError(f"Migrations require PostgreSQL {database}.")
    if connection.execute(text("SELECT current_database()")).scalar_one() != database:
        raise RuntimeError(f"Migrations are allowed only on {database} for this target.")
    if connection.execute(text("SELECT current_schema()")).scalar_one() != "public":
        raise RuntimeError(f"Migrations require the public schema of {database}.")
    if target == "production":
        check_database_identity(connection, MIGRATION_ROLE)
        lock_key = "aurameme_prod:alembic"
        connection.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": lock_key})
    if target == 'demo':
        from app.demo import demo_connection
        from sqlalchemy import inspect
        demo_connection(connection)
        inspector = inspect(connection)
        if (inspector.get_view_names() or inspector.get_materialized_view_names() or inspector.get_sequence_names()
                or connection.scalar(text("SELECT count(*) FROM pg_namespace WHERE nspname NOT IN ('public','information_schema') AND nspname NOT LIKE 'pg_%'"))):
            raise RuntimeError('Unexpected demo schema objects; stop for review.')
        tables = set(inspect(connection).get_table_names())
        if tables:
            from app.demo import reviewed_demo_schema
            reviewed_demo_schema(connection, allow_previous=operation.__name__ == 'upgrade')
        elif connection.scalar(text("SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public'")):
            raise RuntimeError('Unexpected functions in empty demo; stop for review.')
    context.configure(connection=connection, target_metadata=Base.metadata,
                      compare_type=True, compare_server_default=True)
    with context.begin_transaction():
        context.run_migrations()
        if target == 'demo':
            from app.demo import reviewed_demo_schema
            reviewed_demo_schema(connection)


def run_online():
    if target == "production":
        if context.config.attributes.get("connection") is not None:
            raise RuntimeError("Production migrations require the dedicated mounted credential.")
        engine = create_db_engine(database_settings(MIGRATION_ROLE))
        try:
            with engine.begin() as connection:
                run_with_connection(connection)
        finally:
            engine.dispose()
        return

    connection = context.config.attributes.get("connection")
    if connection is not None:
        run_with_connection(connection)
        return
    value = os.environ.get(variable)
    if not value:
        raise RuntimeError(f"Set {variable} explicitly; migrations never default to development.")
    try:
        settings = Settings(_env_file=None, database_url=value)
    except ValidationError:
        raise RuntimeError(f"Invalid {variable}; use a PostgreSQL psycopg URL.") from None
    if make_url(settings.database_url.get_secret_value()).database != database:
        raise RuntimeError(f"{variable} must target {database}.")
    if target == 'demo':
        from app.demo import validate_demo_url
        validate_demo_url(value)
    engine = create_db_engine(settings)
    try:
        with engine.begin() as connection:
            run_with_connection(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("Migrations require online identity checks; offline SQL is disabled.")
try:
    run_online()
except SQLAlchemyError:
    raise RuntimeError(f"PostgreSQL migration failed; check availability and schema on {database}.") from None
