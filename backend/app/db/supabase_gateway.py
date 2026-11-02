from collections.abc import Mapping
from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import Settings


class SupabaseRequestError(Exception):
    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"Supabase request failed with status {status_code}")


class SupabaseUnavailableError(Exception):
    pass


class SupabaseGateway:
    """Use caller access tokens so Supabase RLS remains active."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._api_key = settings.supabase_anon_key.get_secret_value()
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            base_url=f"{str(settings.supabase_url).rstrip('/')}/",
            timeout=httpx.Timeout(10.0),
        )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def sign_up(
        self,
        email: str,
        password: str,
        display_name: str,
    ) -> dict[str, Any]:
        return await self._request_json(
            "POST",
            "auth/v1/signup",
            json={
                "email": email,
                "password": password,
                "data": {"full_name": display_name},
            },
        )

    async def sign_in(self, email: str, password: str) -> dict[str, Any]:
        return await self._request_json(
            "POST",
            "auth/v1/token",
            params={"grant_type": "password"},
            json={"email": email, "password": password},
        )

    async def refresh_session(self, refresh_token: str) -> dict[str, Any]:
        return await self._request_json(
            "POST",
            "auth/v1/token",
            params={"grant_type": "refresh_token"},
            json={"refresh_token": refresh_token},
        )

    async def sign_out(self, access_token: str) -> None:
        await self._request(
            "POST",
            "auth/v1/logout",
            access_token=access_token,
        )

    async def get_user(self, access_token: str) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "auth/v1/user",
            access_token=access_token,
        )

    async def get_profile(
        self,
        access_token: str,
        user_id: str,
    ) -> dict[str, Any] | None:
        rows = await self._request_json(
            "GET",
            "rest/v1/profiles",
            access_token=access_token,
            params={
                "select": "id,display_name,unit_system,goal_weight_kg,gym_name,locale",
                "id": f"eq.{user_id}",
                "limit": "1",
            },
        )
        return rows[0] if rows else None

    async def update_profile(
        self,
        access_token: str,
        user_id: str,
        fields: Mapping[str, Any],
    ) -> dict[str, Any] | None:
        rows = await self._request_json(
            "PATCH",
            "rest/v1/profiles",
            access_token=access_token,
            params={"id": f"eq.{user_id}"},
            headers={"Prefer": "return=representation"},
            json=dict(fields),
        )
        return rows[0] if rows else None

    async def list_weight_entries(
        self,
        access_token: str,
        user_id: str,
    ) -> list[dict[str, Any]]:
        return await self._request_json(
            "GET",
            "rest/v1/weight_entries",
            access_token=access_token,
            params={
                "select": "id,recorded_on,weight_kg",
                "user_id": f"eq.{user_id}",
                "order": "recorded_on.desc,created_at.desc",
            },
        )

    async def create_weight_entry(
        self,
        access_token: str,
        user_id: str,
        recorded_on: str,
        weight_kg: str,
    ) -> dict[str, Any] | None:
        rows = await self._request_json(
            "POST",
            "rest/v1/weight_entries",
            access_token=access_token,
            headers={"Prefer": "return=representation"},
            json={
                "user_id": user_id,
                "recorded_on": recorded_on,
                "weight_kg": weight_kg,
            },
        )
        return rows[0] if rows else None

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        access_token: str | None = None,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
        json: Mapping[str, Any] | None = None,
    ) -> Any:
        response = await self._request(
            method,
            path,
            access_token=access_token,
            params=params,
            headers=headers,
            json=json,
        )
        if not response.content:
            return None
        return response.json()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        access_token: str | None = None,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
        json: Mapping[str, Any] | None = None,
    ) -> httpx.Response:
        request_headers = {"apikey": self._api_key}
        if access_token is not None:
            request_headers["Authorization"] = f"Bearer {access_token}"
        if headers is not None:
            request_headers.update(headers)

        try:
            response = await self._client.request(
                method,
                path,
                params=params,
                headers=request_headers,
                json=json,
            )
        except httpx.HTTPError as error:
            raise SupabaseUnavailableError from error

        if response.is_error:
            raise SupabaseRequestError(response.status_code)
        return response