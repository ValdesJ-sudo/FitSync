from typing import Any

import httpx
import pytest

from app.core.config import Settings
from app.db.supabase_gateway import SupabaseGateway, SupabaseRequestError


@pytest.mark.asyncio
async def test_profile_update_uses_anon_key_and_user_token() -> None:
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json=[
                {
                    "id": "current-user",
                    "display_name": "Ada",
                    "unit_system": "metric",
                    "goal_weight_kg": None,
                    "gym_name": None,
                    "locale": "es",
                }
            ],
        )

    client = httpx.AsyncClient(
        base_url="https://fitsync-test.supabase.co/",
        transport=httpx.MockTransport(respond),
    )
    gateway = SupabaseGateway(
        Settings(
            supabase_url="https://fitsync-test.supabase.co",
            supabase_anon_key="test-anon-key",
        ),
        client=client,
    )
    try:
        result: dict[str, Any] | None = await gateway.update_profile(
            "user-access-token",
            "current-user",
            {"unit_system": "imperial"},
        )
    finally:
        await client.aclose()

    assert result is not None
    assert len(requests) == 1
    assert requests[0].url.path == "/rest/v1/profiles"
    assert requests[0].headers["apikey"] == "test-anon-key"
    assert requests[0].headers["authorization"] == "Bearer user-access-token"
    assert requests[0].read() == b'{"unit_system":"imperial"}'


@pytest.mark.asyncio
async def test_save_routine_uses_atomic_rpc_and_reads_saved_routine() -> None:
    requests: list[httpx.Request] = []
    routine_id = "routine-id"

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/rest/v1/rpc/save_routine":
            return httpx.Response(200, json=routine_id)
        return httpx.Response(
            200,
            json=[
                {
                    "id": routine_id,
                    "name": "Día de pecho",
                    "description": None,
                    "is_archived": False,
                    "created_at": "2026-11-05T12:00:00Z",
                    "updated_at": "2026-11-05T12:00:00Z",
                    "routine_exercises": [
                        {
                            "id": "routine-exercise-id",
                            "exercise_id": "exercise-id",
                            "position": 0,
                            "target_sets": 4,
                            "target_reps": 8,
                            "target_weight_kg": "42.50",
                            "rest_seconds": 90,
                            "notes": None,
                            "exercise": {"id": "exercise-id", "name": "Press de banca"},
                        }
                    ],
                }
            ],
        )

    client = httpx.AsyncClient(
        base_url="https://fitsync-test.supabase.co/",
        transport=httpx.MockTransport(respond),
    )
    gateway = SupabaseGateway(
        Settings(
            supabase_url="https://fitsync-test.supabase.co",
            supabase_anon_key="test-anon-key",
        ),
        client=client,
    )
    try:
        saved = await gateway.save_routine(
            "user-access-token",
            "current-user",
            None,
            {
                "name": "Día de pecho",
                "description": None,
                "is_archived": False,
                "exercises": [
                    {
                        "exercise_id": "exercise-id",
                        "target_sets": 4,
                        "target_reps": 8,
                        "target_weight_kg": "42.50",
                        "rest_seconds": 90,
                        "notes": None,
                    }
                ],
            },
        )
    finally:
        await client.aclose()

    assert saved is not None
    assert saved["exercises"][0]["exercise_name"] == "Press de banca"
    assert [request.url.path for request in requests] == [
        "/rest/v1/rpc/save_routine",
        "/rest/v1/routines",
    ]
    assert requests[0].headers["apikey"] == "test-anon-key"
    assert requests[0].headers["authorization"]
    assert requests[0].read() == (
        b'{"p_routine_id":null,"p_name":"D\xc3\xada de pecho",'
        b'"p_description":null,"p_is_archived":false,"p_exercises":['
        b'{"exercise_id":"exercise-id","target_sets":4,"target_reps":8,'
        b'"target_weight_kg":"42.50","rest_seconds":90,"notes":null}]}'
    )
    assert requests[1].url.params["id"] == "eq.routine-id"
    assert requests[1].url.params["user_id"] == "eq.current-user"


@pytest.mark.asyncio
async def test_save_meal_uses_atomic_rpc_and_calculates_macros_from_grams() -> None:
    requests: list[httpx.Request] = []
    meal_id = "meal-id"

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/rest/v1/rpc/save_meal":
            return httpx.Response(200, json=meal_id)
        return httpx.Response(
            200,
            json=[
                {
                    "id": meal_id,
                    "name": "Desayuno",
                    "consumed_at": "2026-11-10T12:00:00Z",
                    "meal_items": [
                        {
                            "id": "meal-item-id",
                            "quantity_g": "50",
                            "food": {
                                "id": "food-id",
                                "name": "Avena",
                                "calories_per_100g": "380",
                                "protein_g_per_100g": "13",
                                "carbohydrates_g_per_100g": "68",
                                "fat_g_per_100g": "7",
                            },
                        }
                    ],
                }
            ],
        )

    client = httpx.AsyncClient(
        base_url="https://fitsync-test.supabase.co/",
        transport=httpx.MockTransport(respond),
    )
    gateway = SupabaseGateway(
        Settings(
            supabase_url="https://fitsync-test.supabase.co",
            supabase_anon_key="test-anon-key",
        ),
        client=client,
    )
    try:
        saved = await gateway.save_meal(
            "user-access-token",
            "current-user",
            {
                "name": "Desayuno",
                "consumed_at": "2026-11-10T12:00:00Z",
                "items": [{"food_id": "food-id", "quantity_g": "50"}],
            },
        )
    finally:
        await client.aclose()

    assert saved is not None
    assert saved["calories"] == 190
    assert saved["protein_g"] == 6.5
    assert saved["carbohydrates_g"] == 34
    assert saved["fat_g"] == 3.5
    assert [request.url.path for request in requests] == [
        "/rest/v1/rpc/save_meal",
        "/rest/v1/meals",
    ]
    assert all(
        request.headers["authorization"] == "Bearer user-access-token"
        for request in requests
    )
    assert requests[1].url.params["user_id"] == "eq.current-user"


@pytest.mark.asyncio
async def test_supabase_error_code_is_available_for_safe_api_error_mapping() -> None:
    client = httpx.AsyncClient(
        base_url="https://fitsync-test.supabase.co/",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                404,
                json={"code": "P0002", "message": "Routine not found"},
            )
        ),
    )
    gateway = SupabaseGateway(
        Settings(
            supabase_url="https://fitsync-test.supabase.co",
            supabase_anon_key="test-anon-key",
        ),
        client=client,
    )
    try:
        with pytest.raises(SupabaseRequestError) as error:
            await gateway._request_json("GET", "rest/v1/routines")
    finally:
        await client.aclose()

    assert error.value.status_code == 404
    assert error.value.error_code == "P0002"
