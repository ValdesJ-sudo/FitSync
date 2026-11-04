from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_supabase_gateway
from app.core.config import Settings
from app.db.supabase_gateway import SupabaseRequestError
from app.main import create_app

USER_ID = uuid4()
OTHER_USER_ID = uuid4()
APP_ORIGIN = "http://localhost:4200"


class FakeSupabaseGateway:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.profile = {
            "id": str(USER_ID),
            "display_name": "Ada",
            "unit_system": "metric",
            "goal_weight_kg": None,
            "gym_name": None,
            "locale": "es",
        }
        self.entries: list[dict[str, Any]] = []
        self.workouts: list[dict[str, Any]] = []
        self.last_user_id: str | None = None
        self.last_access_token: str | None = None
        self.last_auth_payload: tuple[str, str] | None = None
        self.invalid_access_tokens: set[str] = set()

    async def sign_up(
        self,
        email: str,
        password: str,
        display_name: str,
    ) -> dict[str, Any]:
        self.last_auth_payload = (email, password)
        return {
            "access_token": "access",
            "refresh_token": "refresh",
            "expires_in": 3600,
            "user": {"id": str(USER_ID), "email": email, "display_name": display_name},
        }

    async def sign_in(self, email: str, password: str) -> dict[str, Any]:
        self.last_auth_payload = (email, password)
        return {
            "access_token": "access",
            "refresh_token": "refresh",
            "expires_in": 3600,
            "user": {"id": str(USER_ID), "email": email},
        }

    async def refresh_session(self, refresh_token: str) -> dict[str, Any]:
        return {
            "access_token": "new-access",
            "refresh_token": refresh_token,
            "expires_in": 3600,
            "user": {"id": str(USER_ID), "email": "ada@example.com"},
        }

    async def sign_out(self, access_token: str) -> None:
        self.last_access_token = access_token

    async def get_user(self, access_token: str) -> dict[str, str]:
        self.last_access_token = access_token
        if access_token in self.invalid_access_tokens:
            raise SupabaseRequestError(401)
        return {"id": str(USER_ID)}

    async def get_profile(
        self,
        access_token: str,
        user_id: str,
    ) -> dict[str, Any] | None:
        self.last_access_token = access_token
        self.last_user_id = user_id
        return self.profile

    async def update_profile(
        self,
        access_token: str,
        user_id: str,
        fields: dict[str, Any],
    ) -> dict[str, Any]:
        self.last_access_token = access_token
        self.last_user_id = user_id
        self.profile.update(fields)
        return self.profile

    async def list_weight_entries(
        self,
        access_token: str,
        user_id: str,
    ) -> list[dict[str, Any]]:
        self.last_access_token = access_token
        self.last_user_id = user_id
        return self.entries

    async def create_weight_entry(
        self,
        access_token: str,
        user_id: str,
        recorded_on: str,
        weight_kg: str,
    ) -> dict[str, Any]:
        self.last_access_token = access_token
        self.last_user_id = user_id
        entry = {
            "id": str(uuid4()),
            "recorded_on": recorded_on,
            "weight_kg": weight_kg,
        }
        self.entries.insert(0, entry)
        return entry

    async def list_workout_sessions(
        self,
        access_token: str,
        user_id: str,
    ) -> list[dict[str, Any]]:
        self.last_access_token = access_token
        self.last_user_id = user_id
        return self.workouts

    async def create_workout_session(
        self,
        access_token: str,
        user_id: str,
        session: dict[str, Any],
    ) -> dict[str, Any] | None:
        return await self.upsert_workout_session(access_token, user_id, session)

    async def upsert_workout_session(
        self,
        access_token: str,
        user_id: str,
        session: dict[str, Any],
    ) -> dict[str, Any] | None:
        self.last_access_token = access_token
        self.last_user_id = user_id
        exercises = []
        for exercise in session.get("exercises", []):
            sets = []
            for set_item in exercise.get("sets", []):
                sets.append({
                    "id": str(set_item.get("id") or uuid4()),
                    "reps": set_item.get("reps"),
                    "weight_kg": set_item.get("weight_kg"),
                })
            exercises.append({
                "id": str(exercise.get("id") or uuid4()),
                "name": exercise.get("name", "Ejercicio"),
                "sets": sets,
            })
        created = {
            "id": str(session.get("id") or uuid4()),
            "name": session["name"],
            "started_at": session["started_at"],
            "ended_at": session.get("ended_at"),
            "notes": session.get("notes", ""),
            "exercises": exercises,
        }
        self.workouts = [
            item for item in self.workouts if item["id"] != created["id"]
        ]
        self.workouts.insert(0, created)
        return created

    async def delete_workout_session(
        self,
        access_token: str,
        user_id: str,
        session_id: str,
    ) -> None:
        self.last_access_token = access_token
        self.last_user_id = user_id


@pytest.fixture
def api_client() -> Iterator[tuple[TestClient, FakeSupabaseGateway]]:
    settings = Settings(
        supabase_url="https://fitsync-test.supabase.co",
        supabase_anon_key="test-anon-key",
    )
    app = create_app(settings)
    gateway = FakeSupabaseGateway(settings)
    app.dependency_overrides[get_supabase_gateway] = lambda: gateway
    with TestClient(app) as client:
        client.cookies.set("fitsync_access", "user-access-token", path="/api")
        yield client, gateway
    app.dependency_overrides.clear()


def test_profile_uses_authenticated_user_and_forwards_session(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.get("/api/v1/account/profile")

    assert response.status_code == 200
    assert response.json()["id"] == str(USER_ID)
    assert gateway.last_user_id == str(USER_ID)
    assert gateway.last_access_token == "user-access-token"


def test_profile_requires_authentication(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, _ = api_client
    client.cookies.clear()

    response = client.get("/api/v1/account/profile")

    assert response.status_code == 401


def test_session_restores_user_from_cookie(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, _ = api_client

    response = client.get("/api/v1/auth/session")

    assert response.status_code == 200
    assert response.json() == {
        "authenticated": True,
        "user": {"id": str(USER_ID), "email": None},
    }


def test_expired_access_cookie_is_refreshed(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client
    gateway.invalid_access_tokens.add("expired-access")
    client.cookies.clear()
    client.cookies.set("fitsync_access", "expired-access", path="/api")
    client.cookies.set("fitsync_refresh", "refresh-token", path="/api")

    response = client.get("/api/v1/account/profile")

    assert response.status_code == 200
    assert gateway.last_access_token == "new-access"
    assert "fitsync_access=new-access" in response.headers["set-cookie"]
    assert "fitsync_refresh=refresh-token" in response.headers["set-cookie"]


def test_invalid_access_cookie_without_refresh_is_cleared(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client
    gateway.invalid_access_tokens.add("expired-access")
    client.cookies.clear()
    client.cookies.set("fitsync_access", "expired-access", path="/api")

    response = client.get("/api/v1/account/profile")

    assert response.status_code == 401
    assert "fitsync_access=" in response.headers["set-cookie"]
    assert "max-age=0" in response.headers["set-cookie"].lower()


def test_signup_sets_httponly_session_cookies_and_never_returns_tokens(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.post(
        "/api/v1/auth/signup",
        json={
            "email": "ada@example.com",
            "password": "correct-horse",
            "display_name": "Ada",
        },
        headers={"Origin": APP_ORIGIN},
    )

    assert response.status_code == 201
    assert gateway.last_auth_payload == ("ada@example.com", "correct-horse")
    assert response.json() == {
        "authenticated": True,
        "user": {"id": str(USER_ID), "email": "ada@example.com"},
    }
    assert "fitsync_access=" in response.headers["set-cookie"]
    assert "fitsync_refresh=" in response.headers["set-cookie"]
    assert "httponly" in response.headers["set-cookie"].lower()


def test_login_sets_httponly_session_cookies_and_never_returns_tokens(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": "correct-horse"},
        headers={"Origin": APP_ORIGIN},
    )

    assert response.status_code == 200
    assert gateway.last_auth_payload == ("ada@example.com", "correct-horse")
    assert response.json()["authenticated"] is True
    assert "access_token" not in response.json()
    assert "fitsync_refresh=" in response.headers["set-cookie"]


def test_profile_update_only_accepts_supported_fields(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.patch(
        "/api/v1/account/profile",
        headers={"Origin": APP_ORIGIN},
        json={
            "unit_system": "imperial",
            "goal_weight_kg": 68.5,
            "gym_name": "Gimnasio local",
        },
    )

    assert response.status_code == 200
    assert response.json()["unit_system"] == "imperial"
    assert response.json()["goal_weight_kg"] == "68.5"
    assert gateway.last_user_id == str(USER_ID)
    assert gateway.profile["gym_name"] == "Gimnasio local"


def test_profile_update_rejects_fields_outside_the_contract(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, _ = api_client

    response = client.patch(
        "/api/v1/account/profile",
        headers={"Origin": APP_ORIGIN},
        json={"id": str(OTHER_USER_ID)},
    )

    assert response.status_code == 422


def test_weight_entry_owner_is_derived_from_the_authenticated_user(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.post(
        "/api/v1/account/weight-entries",
        headers={"Origin": APP_ORIGIN},
        json={
            "recorded_on": "2026-11-01",
            "weight_kg": 72.4,
            "user_id": str(OTHER_USER_ID),
        },
    )

    assert response.status_code == 422
    assert gateway.last_user_id is None


def test_weight_entry_is_saved_for_authenticated_user(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.post(
        "/api/v1/account/weight-entries",
        headers={"Origin": APP_ORIGIN},
        json={"recorded_on": "2026-11-01", "weight_kg": 72.4},
    )

    assert response.status_code == 201
    assert response.json()["recorded_on"] == "2026-11-01"
    assert gateway.last_user_id == str(USER_ID)
    assert gateway.last_access_token == "user-access-token"


def test_invalid_weight_is_rejected_before_database_access(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.post(
        "/api/v1/account/weight-entries",
        headers={"Origin": APP_ORIGIN},
        json={"recorded_on": "2026-11-01", "weight_kg": 0},
    )

    assert response.status_code == 422
    assert gateway.last_user_id is None


def test_workout_session_is_saved_for_authenticated_user(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.post(
        "/api/v1/account/workouts",
        headers={"Origin": APP_ORIGIN},
        json={
            "name": "Día de pecho",
            "started_at": "2026-11-03T09:00:00Z",
            "ended_at": "2026-11-03T10:00:00Z",
            "notes": "Buena sesión",
            "exercises": [
                {
                    "name": "Press de banca",
                    "sets": [{"reps": 8, "weight_kg": 42.5}],
                }
            ],
        },
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Día de pecho"
    assert gateway.last_user_id == str(USER_ID)
    assert gateway.last_access_token == "user-access-token"
    assert response.json()["exercises"][0]["sets"][0]["reps"] == 8

    history = client.get("/api/v1/account/workouts")
    assert history.status_code == 200
    assert history.json()[0]["id"] == response.json()["id"]
    assert history.json()[0]["exercises"][0]["name"] == "Press de banca"


def test_active_workout_without_exercises_can_sync(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.post(
        "/api/v1/account/workouts/sync",
        headers={"Origin": APP_ORIGIN},
        json={
            "id": str(uuid4()),
            "name": "Sesión en curso",
            "started_at": "2026-11-03T09:00:00Z",
            "ended_at": None,
            "notes": "",
            "exercises": [],
        },
    )

    assert response.status_code == 201
    assert response.json()["ended_at"] is None
    assert response.json()["exercises"] == []
    assert gateway.last_user_id == str(USER_ID)


def test_write_request_requires_an_allowed_origin(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, _ = api_client

    response = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "https://untrusted.example"},
    )

    assert response.status_code == 403


def test_logout_revokes_session_and_clears_cookies(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": APP_ORIGIN},
    )

    assert response.status_code == 200
    assert response.json() == {"signed_out": True}
    assert gateway.last_access_token == "user-access-token"
    assert "fitsync_access=" in response.headers["set-cookie"]
    assert "max-age=0" in response.headers["set-cookie"].lower()
