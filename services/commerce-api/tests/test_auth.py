"""Integration tests: need a migrated database. Every change is rolled back."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from commerce_api.core.config import get_settings
from commerce_api.db.session import get_db, get_engine
from commerce_api.main import app
from commerce_api.models import User

NEW_USER: dict[str, Any] = {
    "email": "Test.User@example.com",
    "password": "correct-horse-9",
    "diet": "veg",
    "allergens": ["peanuts"],
}


@pytest.fixture
def db() -> Iterator[Session]:
    try:
        connection = get_engine().connect()
    except OperationalError:
        pytest.skip("PostgreSQL is not reachable")
    transaction = connection.begin()
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        app.dependency_overrides[get_db] = lambda: session
        yield session
    app.dependency_overrides.clear()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db: Session) -> TestClient:
    return TestClient(app)


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_register_then_read_own_profile(client: TestClient, db: Session) -> None:
    token = client.post("/api/auth/register", json=NEW_USER).json()["access_token"]

    body = client.get("/api/me", headers=bearer(token)).json()

    assert body["email"] == "test.user@example.com"
    assert body["profile"]["allergens"] == ["peanut"]
    stored = db.scalar(select(User).where(User.email == body["email"]))
    assert stored is not None and stored.password_hash is not None
    assert NEW_USER["password"] not in stored.password_hash


def test_duplicate_email_is_rejected(client: TestClient) -> None:
    client.post("/api/auth/register", json=NEW_USER)

    again = client.post("/api/auth/register", json=NEW_USER)

    assert again.status_code == 409


def test_login(client: TestClient) -> None:
    client.post("/api/auth/register", json=NEW_USER)
    good = {"email": NEW_USER["email"], "password": NEW_USER["password"]}

    assert client.post("/api/auth/login", json=good).status_code == 200
    wrong = client.post("/api/auth/login", json={**good, "password": "nope-nope"})
    unknown = client.post("/api/auth/login", json={**good, "email": "no@example.com"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


@pytest.mark.parametrize(
    "changes", [{"allergens": ["mystery"]}, {"diet": "vegan"}, {"password": "short"}]
)
def test_invalid_registration(client: TestClient, changes: dict[str, Any]) -> None:
    response = client.post("/api/auth/register", json={**NEW_USER, **changes})

    assert response.status_code == 422


def _token(secret: str, minutes: int) -> str:
    claims = {"sub": str(uuid.uuid4()), "exp": datetime.now(UTC) + timedelta(minutes=minutes)}
    return jwt.encode(claims, secret, algorithm="HS256")


@pytest.mark.parametrize("kind", ["missing", "garbage", "forged", "expired", "unknown_user"])
def test_bad_tokens_get_401(client: TestClient, kind: str) -> None:
    secret = get_settings().jwt_secret.get_secret_value()
    headers = {
        "missing": {},
        "garbage": bearer("abc"),
        "forged": bearer(_token("x" * 40, 5)),
        "expired": bearer(_token(secret, -5)),
        "unknown_user": bearer(_token(secret, 5)),
    }[kind]

    assert client.get("/api/me", headers=headers).status_code == 401
