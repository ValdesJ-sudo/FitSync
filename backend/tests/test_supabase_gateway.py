from typing import Any

import httpx
import pytest

from app.core.config import Settings
from app.db.supabase_gateway import SupabaseGateway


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
