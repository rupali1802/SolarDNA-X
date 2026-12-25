"""
Bootstraps a fresh database: creates the tables (if they don't exist yet),
the ADMIN/OPERATOR roles, and the first admin user (from FIRST_ADMIN_* in
.env). Safe to re-run -- skips anything that already exists.

    cd backend && python scripts/seed_db.py

For quick local development this uses Base.metadata.create_all(), which
is fine for a first run. Once the schema needs to evolve, switch to
Alembic migrations (see alembic/ -- run
`alembic revision --autogenerate -m "..."` then `alembic upgrade head`).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.database import SessionLocal, engine, Base
from app.core.security import hash_password
from app.core.config import settings
from app.models import Role, RoleName, User  # noqa: F401 -- registers every model on Base.metadata


def main():
    print(f"Creating tables (if missing) on {settings.DATABASE_URL.split('@')[-1]} ...")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        for role_name in (RoleName.ADMIN, RoleName.OPERATOR):
            if not db.query(Role).filter(Role.name == role_name).first():
                db.add(Role(name=role_name, description=f"{role_name.value} role"))
        db.commit()

        admin_role = db.query(Role).filter(Role.name == RoleName.ADMIN).first()
        existing = db.query(User).filter(User.email == settings.FIRST_ADMIN_EMAIL).first()
        if existing:
            print(f"Admin user '{settings.FIRST_ADMIN_EMAIL}' already exists -- skipping.")
        else:
            db.add(User(
                full_name=settings.FIRST_ADMIN_NAME,
                email=settings.FIRST_ADMIN_EMAIL,
                phone_number=settings.FIRST_ADMIN_PHONE or None,
                hashed_password=hash_password(settings.FIRST_ADMIN_PASSWORD),
                role_id=admin_role.id,
                is_active=True,
            ))
            db.commit()
            print(f"Created first admin: {settings.FIRST_ADMIN_EMAIL}")
            print("Password is the FIRST_ADMIN_PASSWORD value from your .env -- change it after first login.")
    finally:
        db.close()

    print("Seed complete.")


if __name__ == "__main__":
    main()
