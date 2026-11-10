from collections.abc import Mapping
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import Settings


class SupabaseRequestError(Exception):
    def __init__(self, status_code: int, error_code: str | None = None) -> None:
        self.status_code = status_code
        self.error_code = error_code
        super().__init__(f"Supabase request failed with status {status_code}")


class SupabaseUnavailableError(Exception):
    pass


class SupabaseGateway:
    """Use caller access tokens so Supabase RLS remains active."""

    _routine_select = (
        "id,name,description,is_archived,created_at,updated_at,"
        "routine_exercises(id,exercise_id,position,target_sets,target_reps,"
        "target_weight_kg,rest_seconds,notes,exercise:exercises(id,name))"
    )
    _meal_select = (
        "id,name,consumed_at,"
        "meal_items(id,quantity_g,food:user_foods("
        "id,name,calories_per_100g,protein_g_per_100g,"
        "carbohydrates_g_per_100g,fat_g_per_100g))"
    )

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

    async def list_foods(self, access_token: str) -> list[dict[str, Any]]:
        return await self._request_json(
            "GET",
            "rest/v1/user_foods",
            access_token=access_token,
            params={
                "select": (
                    "id,name,calories_per_100g,protein_g_per_100g,"
                    "carbohydrates_g_per_100g,fat_g_per_100g"
                ),
                "order": "name.asc",
            },
        )

    async def create_food(
        self,
        access_token: str,
        user_id: str,
        food: Mapping[str, Any],
    ) -> dict[str, Any] | None:
        rows = await self._request_json(
            "POST",
            "rest/v1/user_foods",
            access_token=access_token,
            headers={"Prefer": "return=representation"},
            json={"user_id": user_id, **food},
        )
        return rows[0] if rows else None

    async def list_meals(
        self,
        access_token: str,
        user_id: str,
        from_at: str,
        to_at: str,
    ) -> list[dict[str, Any]]:
        rows = await self._request_json(
            "GET",
            "rest/v1/meals",
            access_token=access_token,
            params={
                "select": self._meal_select,
                "user_id": f"eq.{user_id}",
                "consumed_at": f"gte.{from_at}",
                "and": f"(consumed_at.lt.{to_at})",
                "order": "consumed_at.desc",
            },
        )
        return [self._meal_response(row) for row in rows]

    async def save_meal(
        self,
        access_token: str,
        user_id: str,
        meal: Mapping[str, Any],
    ) -> dict[str, Any] | None:
        result = await self._request_json(
            "POST",
            "rest/v1/rpc/save_meal",
            access_token=access_token,
            json={
                "p_name": meal["name"],
                "p_consumed_at": meal["consumed_at"],
                "p_items": meal["items"],
            },
        )
        if not result:
            return None
        rows = await self._request_json(
            "GET",
            "rest/v1/meals",
            access_token=access_token,
            params={
                "select": self._meal_select,
                "id": f"eq.{result}",
                "user_id": f"eq.{user_id}",
                "limit": "1",
            },
        )
        return self._meal_response(rows[0]) if rows else None

    async def delete_meal(
        self,
        access_token: str,
        user_id: str,
        meal_id: str,
    ) -> bool:
        rows = await self._request_json(
            "DELETE",
            "rest/v1/meals",
            access_token=access_token,
            params={"id": f"eq.{meal_id}", "user_id": f"eq.{user_id}"},
            headers={"Prefer": "return=representation"},
        )
        return bool(rows)

    @staticmethod
    def _meal_response(row: Mapping[str, Any]) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        totals = {
            "calories": Decimal(0),
            "protein_g": Decimal(0),
            "carbohydrates_g": Decimal(0),
            "fat_g": Decimal(0),
        }
        nutrient_fields = {
            "calories": "calories_per_100g",
            "protein_g": "protein_g_per_100g",
            "carbohydrates_g": "carbohydrates_g_per_100g",
            "fat_g": "fat_g_per_100g",
        }
        for item in row.get("meal_items") or []:
            food = item.get("food")
            if not food:
                continue
            quantity_g = Decimal(str(item["quantity_g"]))
            ratio = quantity_g / Decimal(100)
            for total_name, food_field in nutrient_fields.items():
                totals[total_name] += Decimal(str(food[food_field])) * ratio
            items.append(
                {
                    "id": item["id"],
                    "food": food,
                    "quantity_g": item["quantity_g"],
                }
            )
        return {
            "id": row["id"],
            "name": row["name"],
            "consumed_at": row["consumed_at"],
            "items": items,
            **{
                key: value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                for key, value in totals.items()
            },
        }

    async def list_exercises(
        self,
        access_token: str,
    ) -> list[dict[str, Any]]:
        return await self._request_json(
            "GET",
            "rest/v1/exercises",
            access_token=access_token,
            params={
                "select": "id,name,muscle_group,equipment",
                "order": "name.asc",
                "limit": "500",
            },
        )

    async def list_routines(
        self,
        access_token: str,
        user_id: str,
    ) -> list[dict[str, Any]]:
        rows = await self._request_json(
            "GET",
            "rest/v1/routines",
            access_token=access_token,
            params={
                "select": self._routine_select,
                "user_id": f"eq.{user_id}",
                "order": "updated_at.desc",
            },
        )
        return [self._routine_response(row) for row in rows]

    async def get_routine(
        self,
        access_token: str,
        user_id: str,
        routine_id: str,
    ) -> dict[str, Any] | None:
        rows = await self._request_json(
            "GET",
            "rest/v1/routines",
            access_token=access_token,
            params={
                "select": self._routine_select,
                "id": f"eq.{routine_id}",
                "user_id": f"eq.{user_id}",
                "limit": "1",
            },
        )
        return self._routine_response(rows[0]) if rows else None

    async def save_routine(
        self,
        access_token: str,
        user_id: str,
        routine_id: str | None,
        routine: Mapping[str, Any],
    ) -> dict[str, Any] | None:
        result = await self._request_json(
            "POST",
            "rest/v1/rpc/save_routine",
            access_token=access_token,
            json={
                "p_routine_id": routine_id,
                "p_name": routine["name"],
                "p_description": routine.get("description"),
                "p_is_archived": routine.get("is_archived", False),
                "p_exercises": routine.get("exercises", []),
            },
        )
        if not result:
            return None
        saved_id = str(result)
        return await self.get_routine(access_token, user_id, saved_id)

    async def delete_routine(
        self,
        access_token: str,
        user_id: str,
        routine_id: str,
    ) -> bool:
        rows = await self._request_json(
            "DELETE",
            "rest/v1/routines",
            access_token=access_token,
            params={
                "id": f"eq.{routine_id}",
                "user_id": f"eq.{user_id}",
            },
            headers={"Prefer": "return=representation"},
        )
        return bool(rows)

    @staticmethod
    def _routine_response(row: Mapping[str, Any]) -> dict[str, Any]:
        routine_exercises = row.get("routine_exercises") or []
        exercises = [
            {
                **exercise,
                "exercise_name": (
                    (exercise.get("exercise") or {}).get("name", "Ejercicio")
                ),
            }
            for exercise in routine_exercises
        ]
        return {
            **row,
            "exercises": sorted(exercises, key=lambda exercise: exercise["position"]),
        }

    async def list_workout_sessions(
        self,
        access_token: str,
        user_id: str,
    ) -> list[dict[str, Any]]:
        sessions = await self._request_json(
            "GET",
            "rest/v1/workout_sessions",
            access_token=access_token,
            params={
                "select": "id,name,started_at,ended_at,notes,routine_id",
                "user_id": f"eq.{user_id}",
                "order": "started_at.desc",
            },
        )
        if not sessions:
            return []

        session_ids = [str(session["id"]) for session in sessions]
        sets = await self._request_json(
            "GET",
            "rest/v1/workout_sets",
            access_token=access_token,
            params={
                "select": "id,session_id,exercise_id,reps,weight_kg",
                "user_id": f"eq.{user_id}",
                "session_id": "in.(%s)" % ",".join(session_ids),
                "order": "session_id.asc,created_at.asc",
            },
        )
        if not sets:
            return [
                {
                    "id": session["id"],
                    "name": session["name"],
                    "started_at": session["started_at"],
                    "ended_at": session.get("ended_at"),
                    "notes": session.get("notes", ""),
                    "routine_id": session.get("routine_id"),
                    "exercises": [],
                }
                for session in sessions
            ]

        exercise_ids = {str(set_row["exercise_id"]) for set_row in sets}
        exercises = await self._request_json(
            "GET",
            "rest/v1/exercises",
            access_token=access_token,
            params={
                "select": "id,name",
                "id": "in.(%s)" % ",".join(sorted(exercise_ids)),
            },
        )
        exercise_names = {str(exercise["id"]): exercise["name"] for exercise in exercises}

        grouped: dict[str, list[dict[str, Any]]] = {session_id: [] for session_id in session_ids}
        for set_row in sets:
            session_id = str(set_row["session_id"])
            exercise_id = str(set_row["exercise_id"])
            exercise_name = exercise_names.get(exercise_id, "Ejercicio")
            exercise = next((item for item in grouped[session_id] if item["name"] == exercise_name), None)
            if exercise is None:
                exercise = {
                    "id": exercise_id,
                    "exercise_id": exercise_id,
                    "name": exercise_name,
                    "sets": [],
                }
                grouped[session_id].append(exercise)
            exercise["sets"].append(
                {
                    "id": set_row["id"],
                    "reps": set_row.get("reps"),
                    "weight_kg": set_row.get("weight_kg"),
                }
            )

        return [
            {
                "id": session["id"],
                "name": session["name"],
                "started_at": session["started_at"],
                "ended_at": session.get("ended_at"),
                "notes": session.get("notes", ""),
                "routine_id": session.get("routine_id"),
                "exercises": grouped.get(str(session["id"]), []),
            }
            for session in sessions
        ]

    async def create_workout_session(
        self,
        access_token: str,
        user_id: str,
        session: Mapping[str, Any],
    ) -> dict[str, Any] | None:
        return await self.upsert_workout_session(
            access_token,
            user_id,
            session,
        )

    async def upsert_workout_session(
        self,
        access_token: str,
        user_id: str,
        session: Mapping[str, Any],
    ) -> dict[str, Any] | None:
        session_id = str(session.get("id") or "")
        payload = {
            "user_id": user_id,
            "name": session["name"],
            "started_at": session["started_at"],
            "ended_at": session.get("ended_at"),
            "notes": session.get("notes", ""),
            "routine_id": session.get("routine_id"),
        }
        if session_id:
            payload["id"] = session_id

        rows: list[dict[str, Any]] | None = None
        if session_id:
            rows = await self._request_json(
                "PATCH",
                "rest/v1/workout_sessions",
                access_token=access_token,
                params={"id": f"eq.{session_id}"},
                headers={"Prefer": "return=representation"},
                json=payload,
            )
        if not rows:
            rows = await self._request_json(
                "POST",
                "rest/v1/workout_sessions",
                access_token=access_token,
                headers={"Prefer": "return=representation"},
                json=payload,
            )
        if not rows:
            return None

        created_session = rows[0]
        session_id = str(created_session["id"])
        await self._request(
            "DELETE",
            "rest/v1/workout_sets",
            access_token=access_token,
            params={"session_id": f"eq.{session_id}"},
        )

        for exercise in session.get("exercises", []):
            exercise_name = str(exercise["name"]).strip()
            if not exercise_name:
                continue

            requested_exercise_id = exercise.get("exercise_id")
            if requested_exercise_id:
                exercise_id = str(requested_exercise_id)
            else:
                existing_exercises = await self._request_json(
                    "GET",
                    "rest/v1/exercises",
                    access_token=access_token,
                    params={
                        "select": "id",
                        "owner_user_id": f"eq.{user_id}",
                        "name": f"eq.{exercise_name}",
                        "limit": "1",
                    },
                )
                if existing_exercises:
                    exercise_id = str(existing_exercises[0]["id"])
                else:
                    created_exercise = await self._request_json(
                        "POST",
                        "rest/v1/exercises",
                        access_token=access_token,
                        headers={"Prefer": "return=representation"},
                        json={
                            "owner_type": "user",
                            "owner_user_id": user_id,
                            "name": exercise_name,
                            "muscle_group": "full_body",
                            "equipment": "other",
                        },
                    )
                    if not created_exercise:
                        continue
                    exercise_id = str(created_exercise[0]["id"])
            if not exercise_id:
                continue

            for index, set_row in enumerate(exercise.get("sets", []), start=1):
                if set_row.get("reps") is None and set_row.get("weight_kg") is None:
                    continue
                await self._request_json(
                    "POST",
                    "rest/v1/workout_sets",
                    access_token=access_token,
                    headers={"Prefer": "return=representation"},
                    json={
                        "session_id": session_id,
                        "user_id": user_id,
                        "exercise_id": exercise_id,
                        "set_number": index,
                        "reps": set_row.get("reps"),
                        "weight_kg": set_row.get("weight_kg"),
                    },
                )

        return created_session

    async def delete_workout_session(
        self,
        access_token: str,
        user_id: str,
        session_id: str,
    ) -> None:
        await self._request(
            "DELETE",
            "rest/v1/workout_sets",
            access_token=access_token,
            params={"session_id": f"eq.{session_id}", "user_id": f"eq.{user_id}"},
        )
        await self._request(
            "DELETE",
            "rest/v1/workout_sessions",
            access_token=access_token,
            params={"id": f"eq.{session_id}", "user_id": f"eq.{user_id}"},
        )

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
        if headers is not None:
            request_headers.update(headers)
        if access_token is not None:
            request_headers["Authorization"] = "Bearer " + access_token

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
            error_code: str | None = None
            try:
                body = response.json()
            except ValueError:
                body = None
            if isinstance(body, dict) and isinstance(body.get("code"), str):
                error_code = body["code"]
            raise SupabaseRequestError(response.status_code, error_code)
        return response