from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from commerce_api.db.session import get_db
from commerce_api.main import app

client = TestClient(app)


@pytest.fixture
def fake_db() -> Iterator[MagicMock]:
    session = MagicMock()
    app.dependency_overrides[get_db] = lambda: session
    yield session
    app.dependency_overrides.clear()


def test_database_connected(fake_db: MagicMock) -> None:
    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json()["database"] == "connected"


def test_database_down_returns_503_without_details(fake_db: MagicMock) -> None:
    fake_db.execute.side_effect = OperationalError("SELECT 1", {}, Exception("secret-host"))

    response = client.get("/health/db")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}