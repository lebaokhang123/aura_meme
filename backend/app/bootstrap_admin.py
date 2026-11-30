"""Interactive first-founder bootstrap for the guarded production database."""
import sys
from datetime import datetime, timezone
from getpass import getpass
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.admin_users import KHANG_DEV_ID
from app.aura_lock import lock_aura_mutation
from app.aura_runtime import initialize_progress
from app.auth_schemas import RegisterInput
from app.config import ConfigurationError
from app.db import create_db_engine
from app.models import AdminAuditLog, Profile, Role, User, UserRole
from app.production import APP_ROLE, PRODUCTION_DATABASE, check_database_identity, database_settings, migration_heads, production_auth, production_enabled, public_origin
from app.security import AuthRuntime


def bootstrap(db: Session, account: RegisterInput, password_hash: str) -> None:
    check_database_identity(db.connection(), APP_ROLE)
    if set(db.scalars(text("SELECT version_num FROM alembic_version"))) != migration_heads():
        raise ConfigurationError("Apply the reviewed schema before bootstrapping.")
    lock_aura_mutation(db)
    db.execute(text("LOCK TABLE roles, user_roles IN SHARE ROW EXCLUSIVE MODE"))
    if db.get(User, KHANG_DEV_ID) or db.scalar(select(UserRole.user_id).join(Role).where(Role.code == "ADMIN").limit(1)):
        raise ConfigurationError("Founder or administrator already exists. Bootstrap refused.")
    now = datetime.now(timezone.utc)
    roles = {role.code: role for role in db.scalars(select(Role).where(Role.code.in_(("USER", "ADMIN"))))}
    for code in ("USER", "ADMIN"):
        if code not in roles:
            roles[code] = Role(id=uuid4(), code=code, description=f"{code} role")
            db.add(roles[code])
    db.add(User(id=KHANG_DEV_ID, username=account.username, email=str(account.email),
                password_hash=password_hash, status="active", created_at=now, updated_at=now))
    db.flush()
    db.add(Profile(user_id=KHANG_DEV_ID, display_name=account.display_name, updated_at=now))
    for role in roles.values():
        db.add(UserRole(user_id=KHANG_DEV_ID, role_id=role.id, granted_at=now))
    db.flush()
    initialize_progress(db, KHANG_DEV_ID, now)
    db.add(AdminAuditLog(id=uuid4(), actor_id=KHANG_DEV_ID, action="production.bootstrap_admin",
                         target_type="user", target_id=str(KHANG_DEV_ID),
                         before_json=None, after_json={"roles": ["ADMIN", "USER"]}, created_at=now))


def main() -> int:
    try:
        if not production_enabled() or not sys.stdin.isatty() or not sys.stderr.isatty():
            raise ConfigurationError("Production bootstrap requires an interactive terminal and production runtime.")
        settings = database_settings()
        runtime = AuthRuntime(production_auth(public_origin()))
        username = input("Founder username: ").strip()
        email = input("Founder email: ").strip()
        name = input("Founder display name: ").strip()
        password = getpass("New founder password: ")
        if password != getpass("Repeat founder password: "):
            raise ConfigurationError("Passwords did not match.")
        account = RegisterInput(username=username, email=email, display_name=name, password=password)
        if input(f"Type {PRODUCTION_DATABASE} {username} to create the founder: ") != f"{PRODUCTION_DATABASE} {username}":
            raise ConfigurationError("Confirmation did not match.")
        engine = create_db_engine(settings)
        try:
            with Session(engine) as db, db.begin():
                bootstrap(db, account, runtime.hasher.hash(password))
        finally:
            engine.dispose()
    except ConfigurationError as error:
        print(error, file=sys.stderr)
        return 1
    except (ValidationError, SQLAlchemyError, EOFError, KeyboardInterrupt):
        print("Founder bootstrap failed. Check account input and the guarded production database.", file=sys.stderr)
        return 1
    print("Founder created with USER and ADMIN roles and an audit entry.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
