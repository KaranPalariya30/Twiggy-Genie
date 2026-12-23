from typing import Any

import pytest
from fastapi.testclient import TestClient

from commerce_api.core.config import get_settings

PROFILE: dict[str, Any] = {
    "diet": "veg",
    "allergens": ["peanuts"],
    "city": "Bangalore",
    "budget": 500,
}
ADDRESS: dict[str, Any] = {"label": "Home", "line1": "1 Test Road", "city": "Pune"}


def new_user(client: TestClient, **changes: Any) -> dict[str, str]:
    response = client.post("/api/eval/token", json={**PROFILE, **changes})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_eval_token_creates_a_fresh_user_with_that_profile(client: TestClient) -> None:
    first = client.get("/api/me", headers=new_user(client)).json()
    second = client.get("/api/me", headers=new_user(client)).json()

    assert first["email"] != second["email"]
    assert first["profile"]["allergens"] == ["peanut"]
    assert first["profile"]["city"] == "Bengaluru"


@pytest.mark.parametrize(
    "changes", [{"diet": "vegan"}, {"allergens": ["mystery"]}, {"city": "Atlantis"}]
)
def test_eval_token_rejects_bad_input(client: TestClient, changes: dict[str, Any]) -> None:
    assert client.post("/api/eval/token", json={**PROFILE, **changes}).status_code == 422


def test_eval_token_is_hidden_in_production(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "app_env", "production")

    assert client.post("/api/eval/token", json=PROFILE).status_code == 404


def test_update_changes_only_what_is_sent(client: TestClient) -> None:
    headers = new_user(client)

    response = client.patch("/api/me/profile", json={"diet": "jain"}, headers=headers)

    assert response.json()["profile"]["diet"] == "jain"
    assert response.json()["profile"]["allergens"] == ["peanut"]


@pytest.mark.parametrize("body", [{"allergens": None}, {"diet": None}, {"user_id": "x"}])
def test_unsafe_updates_are_rejected(client: TestClient, body: dict[str, Any]) -> None:
    response = client.patch("/api/me/profile", json=body, headers=new_user(client))

    assert response.status_code == 422


def test_only_one_default_address(client: TestClient) -> None:
    headers = new_user(client)
    client.post("/api/me/addresses", json=ADDRESS, headers=headers)
    client.post(
        "/api/me/addresses", json={**ADDRESS, "label": "Work", "is_default": True}, headers=headers
    )

    addresses = client.get("/api/me/addresses", headers=headers).json()

    assert {a["label"]: a["is_default"] for a in addresses} == {"Home": False, "Work": True}


def test_users_cannot_see_or_delete_each_others_addresses(client: TestClient) -> None:
    owner, stranger = new_user(client), new_user(client)
    address_id = client.post("/api/me/addresses", json=ADDRESS, headers=owner).json()["id"]
    url = f"/api/me/addresses/{address_id}"

    assert client.get("/api/me/addresses", headers=stranger).json() == []
    assert client.delete(url, headers=stranger).status_code == 404
    assert client.delete(url, headers=owner).status_code == 204


def test_addresses_require_login(client: TestClient) -> None:
    assert client.get("/api/me/addresses").status_code == 401
