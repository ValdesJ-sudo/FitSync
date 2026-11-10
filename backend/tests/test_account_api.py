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
        self.foods: list[dict[str, Any]] = []
        self.food_owners: dict[str, str] = {}
        self.meals: list[dict[str, Any]] = []
        self.meal_owners: dict[str, str] = {}
        self.workouts: list[dict[str, Any]] = []
        self.routines: dict[str, dict[str, Any]] = {}
        self.routine_owners: dict[str, str] = {}
        self.routine_save_error: SupabaseRequestError | None = None
        self.exercise_catalog = [
            {
                "id": str(uuid4()),
                "name": "Press de banca",
                "muscle_group": "chest",
                "equipment": "barbell",
            }
        ]
        self.last_user_id: str | None = None
        self.last_access_token: str | None = None
        self.last_workout: dict[str, Any] | None = None
        self.last_auth_payload: tuple[str, str] | None = None
        self.invalid_access_tokens: set[str] = set()
        self.signup_requires_confirmation = False

    async def sign_up(
        self,
        email: str,
        password: str,
        display_name: str,
    ) -> dict[str, Any]:
        self.last_auth_payload = (email, password)
        if self.signup_requires_confirmation:
            return {
                "id": str(USER_ID),
                "email": email,
                "display_name": display_name,
            }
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

    async def list_foods(self, access_token: str) -> list[dict[str, Any]]:
        self.last_access_token = access_token
        return [
            food for food in self.foods
            if self.food_owners[food["id"]] == str(USER_ID)
        ]

    async def create_food(
        self,
        access_token: str,
        user_id: str,
        food: dict[str, Any],
    ) -> dict[str, Any]:
        self.last_access_token = access_token
        self.last_user_id = user_id
        created = {"id": str(uuid4()), **food}
        self.foods.append(created)
        self.food_owners[created["id"]] = user_id
        return created

    async def list_meals(
        self,
        access_token: str,
        user_id: str,
        from_at: str,
        to_at: str,
    ) -> list[dict[str, Any]]:
        self.last_access_token = access_token
        self.last_user_id = user_id
        return [
            meal for meal in self.meals
            if self.meal_owners[meal["id"]] == user_id
        ]

    async def save_meal(
        self,
        access_token: str,
        user_id: str,
        meal: dict[str, Any],
    ) -> dict[str, Any]:
        self.last_access_token = access_token
        self.last_user_id = user_id
        items = []
        totals = {
            "calories": 0.0,
            "protein_g": 0.0,
            "carbohydrates_g": 0.0,
            "fat_g": 0.0,
        }
        for item in meal["items"]:
            food = next(
                item_food for item_food in self.foods
                if item_food["id"] == item["food_id"]
            )
            quantity_g = float(item["quantity_g"])
            factor = quantity_g / 100
            totals["calories"] += float(food["calories_per_100g"]) * factor
            totals["protein_g"] += float(food["protein_g_per_100g"]) * factor
            totals["carbohydrates_g"] += float(food["carbohydrates_g_per_100g"]) * factor
            totals["fat_g"] += float(food["fat_g_per_100g"]) * factor
            items.append({
                "id": str(uuid4()),
                "food": food,
                "quantity_g": item["quantity_g"],
            })
        created = {
            "id": str(uuid4()),
            "name": meal["name"],
            "consumed_at": meal["consumed_at"],
            "items": items,
            **totals,
        }
        self.meals.append(created)
        self.meal_owners[created["id"]] = user_id
        return created

    async def delete_meal(
        self,
        access_token: str,
        user_id: str,
        meal_id: str,
    ) -> bool:
        self.last_access_token = access_token
        self.last_user_id = user_id
        if self.meal_owners.get(meal_id) != user_id:
            return False
        self.meals = [meal for meal in self.meals if meal["id"] != meal_id]
        del self.meal_owners[meal_id]
        return True

    async def list_exercises(self, access_token: str) -> list[dict[str, Any]]:
        self.last_access_token = access_token
        return self.exercise_catalog

    async def list_routines(
        self,
        access_token: str,
        user_id: str,
    ) -> list[dict[str, Any]]:
        self.last_access_token = access_token
        self.last_user_id = user_id
        return [
            routine
            for routine_id, routine in self.routines.items()
            if self.routine_owners[routine_id] == user_id
        ]

    async def get_routine(
        self,
        access_token: str,
        user_id: str,
        routine_id: str,
    ) -> dict[str, Any] | None:
        self.last_access_token = access_token
        self.last_user_id = user_id
        if self.routine_owners.get(routine_id) != user_id:
            return None
        return self.routines.get(routine_id)

    async def save_routine(
        self,
        access_token: str,
        user_id: str,
        routine_id: str | None,
        routine: dict[str, Any],
    ) -> dict[str, Any] | None:
        self.last_access_token = access_token
        self.last_user_id = user_id
        if self.routine_save_error is not None:
            raise self.routine_save_error
        if routine_id and self.routine_owners.get(routine_id) != user_id:
            return None
        saved_id = routine_id or str(uuid4())
        exercises = [
            {
                "id": str(uuid4()),
                "position": position,
                "exercise_name": next(
                    exercise["name"]
                    for exercise in self.exercise_catalog
                    if exercise["id"] == item["exercise_id"]
                ),
                **item,
            }
            for position, item in enumerate(routine["exercises"])
        ]
        saved = {
            "id": saved_id,
            "name": routine["name"],
            "description": routine["description"],
            "is_archived": routine["is_archived"],
            "created_at": "2026-11-05T12:00:00Z",
            "updated_at": "2026-11-05T12:00:00Z",
            "exercises": exercises,
        }
        self.routines[saved_id] = saved
        self.routine_owners[saved_id] = user_id
        return saved

    async def delete_routine(
        self,
        access_token: str,
        user_id: str,
        routine_id: str,
    ) -> bool:
        self.last_access_token = access_token
        self.last_user_id = user_id
        if self.routine_owners.get(routine_id) != user_id:
            return False
        del self.routines[routine_id]
        del self.routine_owners[routine_id]
        return True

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
        self.last_workout = session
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
            "routine_id": session.get("routine_id"),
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


def test_signup_with_email_confirmation_user_response_does_not_create_a_session(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client
    gateway.signup_requires_confirmation = True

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
    assert response.json() == {
        "authenticated": False,
        "user": {"id": str(USER_ID), "email": "ada@example.com"},
    }
    assert "set-cookie" not in response.headers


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


def test_food_and_meal_records_are_scoped_to_the_authenticated_user(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client
    headers = {"Origin": APP_ORIGIN}
    food_response = client.post(
        "/api/v1/account/foods",
        headers=headers,
        json={
            "name": "Avena",
            "calories_per_100g": 380,
            "protein_g_per_100g": 13,
            "carbohydrates_g_per_100g": 68,
            "fat_g_per_100g": 7,
        },
    )

    assert food_response.status_code == 201
    food_id = food_response.json()["id"]
    assert gateway.last_user_id == str(USER_ID)
    assert gateway.last_access_token == "user-access-token"
    assert client.get("/api/v1/account/foods").json()[0]["id"] == food_id

    meal_response = client.post(
        "/api/v1/account/meals",
        headers=headers,
        json={
            "name": "Desayuno",
            "consumed_at": "2026-11-10T12:00:00-03:00",
            "items": [{"food_id": food_id, "quantity_g": 50}],
        },
    )

    assert meal_response.status_code == 201
    assert meal_response.json()["consumed_at"] == "2026-11-10T15:00:00Z"
    assert meal_response.json()["calories"] == 190.0
    assert meal_response.json()["protein_g"] == 6.5
    assert gateway.last_user_id == str(USER_ID)
    assert gateway.last_workout is None

    meals_response = client.get(
        "/api/v1/account/meals",
        params={
            "from_at": "2026-11-10T03:00:00Z",
            "to_at": "2026-11-11T03:00:00Z",
        },
    )
    assert meals_response.status_code == 200
    assert meals_response.json()[0]["id"] == meal_response.json()["id"]

    delete_response = client.delete(
        f"/api/v1/account/meals/{meal_response.json()['id']}",
        headers=headers,
    )
    assert delete_response.status_code == 200
    assert delete_response.json() == {"deleted": True}


def test_food_creation_rejects_client_supplied_owner_and_invalid_macros(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client
    response = client.post(
        "/api/v1/account/foods",
        headers={"Origin": APP_ORIGIN},
        json={
            "name": "Alimento",
            "calories_per_100g": 10,
            "protein_g_per_100g": 101,
            "carbohydrates_g_per_100g": 0,
            "fat_g_per_100g": 0,
            "user_id": str(OTHER_USER_ID),
        },
    )

    assert response.status_code == 422
    assert gateway.foods == []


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


def test_workout_started_from_routine_keeps_routine_and_exercise_references(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client
    routine_id = str(uuid4())
    exercise_id = gateway.exercise_catalog[0]["id"]

    response = client.post(
        "/api/v1/account/workouts/sync",
        headers={"Origin": APP_ORIGIN},
        json={
            "id": str(uuid4()),
            "name": "Día de pecho",
            "started_at": "2026-11-10T12:00:00Z",
            "ended_at": None,
            "routine_id": routine_id,
            "notes": "",
            "exercises": [
                {
                    "exercise_id": exercise_id,
                    "name": "Press de banca",
                    "sets": [{"reps": 8, "weight_kg": 42.5}],
                }
            ],
        },
    )

    assert response.status_code == 201
    assert response.json()["routine_id"] == routine_id
    assert response.json()["exercises"][0]["exercise_id"] == exercise_id
    assert gateway.last_workout is not None
    assert gateway.last_workout["routine_id"] == routine_id
    assert str(gateway.last_workout["exercises"][0]["exercise_id"]) == exercise_id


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


def test_routine_crud_uses_authenticated_owner_and_catalog_exercises(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client
    exercise_id = gateway.exercise_catalog[0]["id"]
    body = {
        "name": "Día de pecho",
        "description": "Fuerza",
        "is_archived": False,
        "exercises": [
            {
                "exercise_id": exercise_id,
                "target_sets": 4,
                "target_reps": 8,
                "target_weight_kg": 42.5,
                "rest_seconds": 90,
                "notes": "Controla el movimiento",
            }
        ],
    }

    exercises_response = client.get("/api/v1/account/exercises")
    assert exercises_response.status_code == 200
    assert exercises_response.json()[0]["id"] == exercise_id
    assert gateway.last_access_token == "user-access-token"

    create_response = client.post(
        "/api/v1/account/routines",
        headers={"Origin": APP_ORIGIN},
        json=body,
    )
    assert create_response.status_code == 201
    routine_id = create_response.json()["id"]
    assert create_response.json()["exercises"][0]["exercise_name"] == "Press de banca"
    assert create_response.json()["exercises"][0]["position"] == 0
    assert gateway.routine_owners[routine_id] == str(USER_ID)

    assert client.get("/api/v1/account/routines").json()[0]["id"] == routine_id
    assert client.get(f"/api/v1/account/routines/{routine_id}").status_code == 200

    body["name"] = "Pecho actualizado"
    update_response = client.put(
        f"/api/v1/account/routines/{routine_id}",
        headers={"Origin": APP_ORIGIN},
        json=body,
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Pecho actualizado"
    assert gateway.last_user_id == str(USER_ID)

    delete_response = client.delete(
        f"/api/v1/account/routines/{routine_id}",
        headers={"Origin": APP_ORIGIN},
    )
    assert delete_response.status_code == 200
    assert delete_response.json() == {"deleted": True}
    assert routine_id not in gateway.routines


def test_routine_request_cannot_choose_another_owner(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client

    response = client.post(
        "/api/v1/account/routines",
        headers={"Origin": APP_ORIGIN},
        json={
            "name": "Rutina manipulada",
            "user_id": str(OTHER_USER_ID),
            "exercises": [],
        },
    )

    assert response.status_code == 422
    assert gateway.routines == {}


def test_routine_endpoints_do_not_disclose_or_mutate_another_users_routine(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client
    routine_id = str(uuid4())
    gateway.routines[routine_id] = {
        "id": routine_id,
        "name": "Rutina privada",
        "description": None,
        "is_archived": False,
        "created_at": "2026-11-05T12:00:00Z",
        "updated_at": "2026-11-05T12:00:00Z",
        "exercises": [],
    }
    gateway.routine_owners[routine_id] = str(OTHER_USER_ID)
    headers = {"Origin": APP_ORIGIN}

    assert client.get(f"/api/v1/account/routines/{routine_id}").status_code == 404
    assert (
        client.put(
            f"/api/v1/account/routines/{routine_id}",
            headers=headers,
            json={"name": "Intento de edición", "exercises": []},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/account/routines/{routine_id}",
            headers=headers,
        ).status_code
        == 404
    )
    assert gateway.routines[routine_id]["name"] == "Rutina privada"
    assert gateway.routine_owners[routine_id] == str(OTHER_USER_ID)


def test_routine_rpc_not_found_is_distinguished_from_a_missing_migration(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client
    gateway.routine_save_error = SupabaseRequestError(404, "PGRST202")
    response = client.post(
        "/api/v1/account/routines",
        headers={"Origin": APP_ORIGIN},
        json={"name": "Rutina nueva", "exercises": []},
    )

    assert response.status_code == 502


def test_routine_rpc_reports_an_owned_routine_not_found(
    api_client: tuple[TestClient, FakeSupabaseGateway],
) -> None:
    client, gateway = api_client
    routine_id = str(uuid4())
    gateway.routine_save_error = SupabaseRequestError(404, "P0002")
    response = client.put(
        f"/api/v1/account/routines/{routine_id}",
        headers={"Origin": APP_ORIGIN},
        json={"name": "Editar rutina", "exercises": []},
    )

    assert response.status_code == 404
