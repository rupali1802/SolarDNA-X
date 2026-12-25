"""
Shared pytest fixtures. Uses an in-memory SQLite database (fast, no
external MySQL needed to run the test suite) -- the application code is
DB-agnostic via SQLAlchemy, so the same code paths run here as against
MySQL in production/docker. Requires: pip install -r requirements.txt
(fastapi, sqlalchemy, pytest, httpx are not available in the sandbox
that built this project, so these tests are written but NOT executed
here -- run them yourself with `pytest` after installing dependencies).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["MQTT_ENABLED"] = "false"  # no broker in the test environment

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.core import database as database_module
from app.models import Role, RoleName, User
from app.core.security import hash_password

TEST_ENGINE = create_engine(
    "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)

# Point the app's session factory at the shared in-memory test DB.
database_module.engine = TEST_ENGINE
database_module.SessionLocal = TestingSessionLocal


@pytest.fixture()
def db_session():
    Base.metadata.create_all(bind=TEST_ENGINE)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=TEST_ENGINE)


@pytest.fixture()
def client(db_session):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.core.database import get_db

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_user(db_session):
    role = Role(name=RoleName.ADMIN)
    db_session.add(role)
    db_session.flush()
    user = User(full_name="Test Admin", email="admin@test.local",
                hashed_password=hash_password("TestPass123!"), role_id=role.id, is_active=True)
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def admin_token(client, admin_user):
    resp = client.post("/api/v1/auth/login", json={"email": "admin@test.local", "password": "TestPass123!"})
    assert resp.status_code == 200
    return resp.json()["access_token"]


@pytest.fixture()
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}
