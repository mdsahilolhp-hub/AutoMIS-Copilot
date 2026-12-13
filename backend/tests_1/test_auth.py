
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.main import app
from backend.models import User
from backend.auth_models import UserSession
from backend.security import verify_password
from backend.config import settings


@pytest.fixture
def test_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    yield TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def client(test_db):
    # Direct TestClient use avoids starting the application's
    # production database lifespan during these isolated tests.
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def origin():
    return {"Origin": settings.cors_origins[0]}


def test_register_creates_user_with_hashed_password(client, test_db, origin):
    payload = {
        "email": "testuser@example.com",
        "password": "SecureTestPassword123!",
    }

    response = client.post(
        "/api/auth/register",
        json=payload,
        headers=origin,
    )

    assert response.status_code == 201
    assert response.json()["email"] == payload["email"]
    assert "automis_session" in response.cookies

    with test_db() as db:
        user = db.scalar(
            select(User).where(User.email == payload["email"])
        )

        assert user is not None
        assert user.password_hash != payload["password"]
        assert verify_password(payload["password"], user.password_hash)


def test_duplicate_registration_is_rejected(client, origin):
    payload = {
        "email": "duplicate@example.com",
        "password": "SecureTestPassword123!",
    }

    first = client.post(
        "/api/auth/register",
        json=payload,
        headers=origin,
    )

    second = client.post(
        "/api/auth/register",
        json=payload,
        headers=origin,
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_login_and_current_user(client, origin):
    payload = {
        "email": "loginuser@example.com",
        "password": "SecureTestPassword123!",
    }

    registration = client.post(
        "/api/auth/register",
        json=payload,
        headers=origin,
    )
    assert registration.status_code == 201

    client.post("/api/auth/logout", headers=origin)

    login = client.post(
        "/api/auth/login",
        json=payload,
        headers=origin,
    )

    assert login.status_code == 200
    assert login.json()["email"] == payload["email"]
    assert "automis_session" in login.cookies

    me = client.get("/api/auth/me")

    assert me.status_code == 200
    assert me.json()["email"] == payload["email"]


def test_login_rejects_wrong_password(client, origin):
    payload = {
        "email": "wrongpassword@example.com",
        "password": "SecureTestPassword123!",
    }

    client.post(
        "/api/auth/register",
        json=payload,
        headers=origin,
    )

    response = client.post(
        "/api/auth/login",
        json={
            "email": payload["email"],
            "password": "IncorrectPassword123!",
        },
        headers=origin,
    )

    assert response.status_code == 401


def test_logout_revokes_session(client, origin):
    payload = {
        "email": "logoutuser@example.com",
        "password": "SecureTestPassword123!",
    }

    registration = client.post(
        "/api/auth/register",
        json=payload,
        headers=origin,
    )

    assert registration.status_code == 201
    assert client.get("/api/auth/me").status_code == 200

    logout = client.post(
        "/api/auth/logout",
        headers=origin,
    )

    assert logout.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_authentication_requires_valid_session(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
