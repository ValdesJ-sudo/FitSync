from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.api.deps import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    CurrentUser,
    SupabaseDependency,
    clear_session_cookies,
    require_same_origin,
)
from app.core.config import Settings
from app.db.supabase_gateway import (
    SupabaseGateway,
    SupabaseRequestError,
    SupabaseUnavailableError,
)
from app.schemas.account import (
    AuthStateResponse,
    AuthenticatedUserResponse,
    ExerciseCatalogResponse,
    FoodCreateRequest,
    FoodResponse,
    MealCreateRequest,
    MealResponse,
    ProfileResponse,
    ProfileUpdateRequest,
    RoutineResponse,
    RoutineSaveRequest,
    SignInRequest,
    SignUpRequest,
    WeightEntryCreateRequest,
    WeightEntryResponse,
    WorkoutSessionCreateRequest,
    WorkoutSessionResponse,
)

router = APIRouter()


@router.post(
    "/auth/signup",
    status_code=status.HTTP_201_CREATED,
    response_model=AuthStateResponse,
    dependencies=[Depends(require_same_origin)],
)
async def sign_up(
    body: SignUpRequest,
    response: Response,
    gateway: SupabaseDependency,
) -> AuthStateResponse:
    try:
        auth_result = await gateway.sign_up(
            body.email,
            body.password,
            body.display_name,
        )
    except SupabaseRequestError as error:
        if error.status_code == 429:
            raise _rate_limited() from error
        if error.status_code < 500:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se pudo crear la cuenta. Verifica los datos e inténtalo nuevamente.",
            ) from error
        raise _supabase_unavailable() from error
    except SupabaseUnavailableError as error:
        raise _supabase_unavailable() from error

    user = _public_user(auth_result.get("user") or auth_result)
    authenticated = _has_session(auth_result)
    if user is None:
        raise _supabase_unavailable()
    if authenticated:
        _set_session_cookies(response, auth_result, gateway.settings)
    return AuthStateResponse(authenticated=authenticated, user=user)


@router.post(
    "/auth/login",
    response_model=AuthStateResponse,
    dependencies=[Depends(require_same_origin)],
)
async def sign_in(
    body: SignInRequest,
    response: Response,
    gateway: SupabaseDependency,
) -> AuthStateResponse:
    try:
        auth_result = await gateway.sign_in(body.email, body.password)
    except SupabaseRequestError as error:
        if error.status_code == 429:
            raise _rate_limited() from error
        if error.status_code < 500:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Correo o contraseña incorrectos.",
            ) from error
        raise _supabase_unavailable() from error
    except SupabaseUnavailableError as error:
        raise _supabase_unavailable() from error

    if not _has_session(auth_result):
        raise _supabase_unavailable()
    user = _public_user(auth_result.get("user"))
    if user is None:
        raise _supabase_unavailable()
    _set_session_cookies(response, auth_result, gateway.settings)
    return AuthStateResponse(
        authenticated=True,
        user=user,
    )


@router.get("/auth/session", response_model=AuthStateResponse)
async def get_session(user: CurrentUser) -> AuthStateResponse:
    return AuthStateResponse(
        authenticated=True,
        user=AuthenticatedUserResponse(id=user.id, email=user.email),
    )


@router.post(
    "/auth/logout",
    dependencies=[Depends(require_same_origin)],
)
async def sign_out(
    request: Request,
    response: Response,
    gateway: SupabaseDependency,
) -> dict[str, bool | str]:
    access_token = request.cookies.get(ACCESS_COOKIE)
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    result: dict[str, bool | str] = {"signed_out": True}

    try:
        await _revoke_session(gateway, access_token, refresh_token)
    except SupabaseRequestError as error:
        if error.status_code == 429:
            response.status_code = status.HTTP_429_TOO_MANY_REQUESTS
            result = {
                "signed_out": False,
                "detail": "Demasiados intentos. Espera un momento antes de volver a intentarlo.",
            }
        elif error.status_code >= 500:
            response.status_code = status.HTTP_502_BAD_GATEWAY
            result = {
                "signed_out": False,
                "detail": "El servicio de autenticación no está disponible.",
            }
        else:
            response.status_code = status.HTTP_502_BAD_GATEWAY
            result = {
                "signed_out": False,
                "detail": "No se pudo cerrar la sesión en el servicio de autenticación.",
            }
    except SupabaseUnavailableError:
        response.status_code = status.HTTP_502_BAD_GATEWAY
        result = {
            "signed_out": False,
            "detail": "El servicio de autenticación no está disponible.",
        }
    finally:
        clear_session_cookies(response, gateway.settings.cookie_secure)

    return result


@router.get("/account/profile", response_model=ProfileResponse)
async def get_profile(
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> ProfileResponse:
    try:
        profile = await gateway.get_profile(
            user.access_token,
            str(user.id),
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró el perfil de esta cuenta.",
        )
    return ProfileResponse.model_validate(profile)


@router.patch(
    "/account/profile",
    response_model=ProfileResponse,
    dependencies=[Depends(require_same_origin)],
)
async def update_profile(
    body: ProfileUpdateRequest,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> ProfileResponse:
    fields = body.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Indica al menos un campo para actualizar.",
        )
    if "display_name" in fields and fields["display_name"] is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El nombre no puede estar vacío.",
        )
    if "unit_system" in fields and fields["unit_system"] is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Selecciona un sistema de unidades.",
        )

    try:
        profile = await gateway.update_profile(
            user.access_token,
            str(user.id),
            fields,
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró el perfil de esta cuenta.",
        )
    return ProfileResponse.model_validate(profile)


@router.get(
    "/account/weight-entries",
    response_model=list[WeightEntryResponse],
)
async def list_weight_entries(
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> list[WeightEntryResponse]:
    try:
        rows = await gateway.list_weight_entries(
            user.access_token,
            str(user.id),
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    return [WeightEntryResponse.model_validate(row) for row in rows]


@router.post(
    "/account/weight-entries",
    response_model=WeightEntryResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_same_origin)],
)
async def create_weight_entry(
    body: WeightEntryCreateRequest,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> WeightEntryResponse:
    try:
        entry = await gateway.create_weight_entry(
            user.access_token,
            str(user.id),
            body.recorded_on.isoformat(),
            str(body.weight_kg),
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    if entry is None:
        raise _supabase_unavailable()
    return WeightEntryResponse.model_validate(entry)


@router.get("/account/foods", response_model=list[FoodResponse])
async def list_foods(
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> list[FoodResponse]:
    try:
        rows = await gateway.list_foods(user.access_token)
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    return [FoodResponse.model_validate(row) for row in rows]


@router.post(
    "/account/foods",
    response_model=FoodResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_same_origin)],
)
async def create_food(
    body: FoodCreateRequest,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> FoodResponse:
    try:
        food = await gateway.create_food(
            user.access_token,
            str(user.id),
            body.model_dump(mode="json"),
        )
    except SupabaseRequestError as error:
        if error.error_code == "23505":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya tienes un alimento con ese nombre.",
            ) from error
        raise _supabase_unavailable() from error
    except SupabaseUnavailableError as error:
        raise _supabase_unavailable() from error
    if food is None:
        raise _supabase_unavailable()
    return FoodResponse.model_validate(food)


@router.get("/account/meals", response_model=list[MealResponse])
async def list_meals(
    from_at: datetime,
    to_at: datetime,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> list[MealResponse]:
    if from_at.utcoffset() is None or to_at.utcoffset() is None or to_at <= from_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Indica un intervalo de fechas válido con zona horaria.",
        )
    if (to_at - from_at).total_seconds() > 31 * 24 * 60 * 60:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El intervalo no puede superar 31 días.",
        )
    try:
        rows = await gateway.list_meals(
            user.access_token,
            str(user.id),
            from_at.isoformat(),
            to_at.isoformat(),
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    return [MealResponse.model_validate(row) for row in rows]


@router.post(
    "/account/meals",
    response_model=MealResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_same_origin)],
)
async def create_meal(
    body: MealCreateRequest,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> MealResponse:
    try:
        meal = await gateway.save_meal(
            user.access_token,
            str(user.id),
            body.model_dump(mode="json"),
        )
    except SupabaseRequestError as error:
        if error.error_code == "42501":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Uno de los alimentos seleccionados no está disponible.",
            ) from error
        raise _supabase_unavailable() from error
    except SupabaseUnavailableError as error:
        raise _supabase_unavailable() from error
    if meal is None:
        raise _supabase_unavailable()
    return MealResponse.model_validate(meal)


@router.delete(
    "/account/meals/{meal_id}",
    dependencies=[Depends(require_same_origin)],
)
async def delete_meal(
    meal_id: UUID,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> dict[str, bool]:
    try:
        deleted = await gateway.delete_meal(
            user.access_token,
            str(user.id),
            str(meal_id),
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró esta comida.",
        )
    return {"deleted": True}


@router.get(
    "/account/exercises",
    response_model=list[ExerciseCatalogResponse],
)
async def list_exercises(
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> list[ExerciseCatalogResponse]:
    try:
        rows = await gateway.list_exercises(user.access_token)
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    return [ExerciseCatalogResponse.model_validate(row) for row in rows]


@router.get(
    "/account/routines",
    response_model=list[RoutineResponse],
)
async def list_routines(
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> list[RoutineResponse]:
    try:
        rows = await gateway.list_routines(user.access_token, str(user.id))
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    return [RoutineResponse.model_validate(row) for row in rows]


@router.get(
    "/account/routines/{routine_id}",
    response_model=RoutineResponse,
)
async def get_routine(
    routine_id: UUID,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> RoutineResponse:
    try:
        routine = await gateway.get_routine(
            user.access_token,
            str(user.id),
            str(routine_id),
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    if routine is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró esta rutina.",
        )
    return RoutineResponse.model_validate(routine)


@router.post(
    "/account/routines",
    response_model=RoutineResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_same_origin)],
)
async def create_routine(
    body: RoutineSaveRequest,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> RoutineResponse:
    try:
        routine = await gateway.save_routine(
            user.access_token,
            str(user.id),
            None,
            body.model_dump(mode="json"),
        )
    except SupabaseRequestError as error:
        raise _routine_write_error(error) from error
    except SupabaseUnavailableError as error:
        raise _supabase_unavailable() from error
    if routine is None:
        raise _supabase_unavailable()
    return RoutineResponse.model_validate(routine)


@router.put(
    "/account/routines/{routine_id}",
    response_model=RoutineResponse,
    dependencies=[Depends(require_same_origin)],
)
async def update_routine(
    routine_id: UUID,
    body: RoutineSaveRequest,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> RoutineResponse:
    try:
        routine = await gateway.save_routine(
            user.access_token,
            str(user.id),
            str(routine_id),
            body.model_dump(mode="json"),
        )
    except SupabaseRequestError as error:
        raise _routine_write_error(error) from error
    except SupabaseUnavailableError as error:
        raise _supabase_unavailable() from error
    if routine is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró esta rutina.",
        )
    return RoutineResponse.model_validate(routine)


@router.delete(
    "/account/routines/{routine_id}",
    dependencies=[Depends(require_same_origin)],
)
async def delete_routine(
    routine_id: UUID,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> dict[str, bool]:
    try:
        deleted = await gateway.delete_routine(
            user.access_token,
            str(user.id),
            str(routine_id),
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró esta rutina.",
        )
    return {"deleted": True}


@router.get(
    "/account/workouts",
    response_model=list[WorkoutSessionResponse],
)
async def list_workouts(
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> list[WorkoutSessionResponse]:
    try:
        rows = await gateway.list_workout_sessions(
            user.access_token,
            str(user.id),
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    return [WorkoutSessionResponse.model_validate(row) for row in rows]


@router.post(
    "/account/workouts",
    response_model=WorkoutSessionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_same_origin)],
)
async def create_workout(
    body: WorkoutSessionCreateRequest,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> WorkoutSessionResponse:
    if not body.exercises:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Añade al menos un ejercicio antes de guardar el entrenamiento.",
        )

    try:
        session = await gateway.upsert_workout_session(
            user.access_token,
            str(user.id),
            {
                "id": body.id,
                "name": body.name,
                "started_at": body.started_at,
                "ended_at": body.ended_at,
                "notes": body.notes,
                "routine_id": str(body.routine_id) if body.routine_id else None,
                "exercises": [exercise.model_dump(mode="python") for exercise in body.exercises],
            },
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    if session is None:
        raise _supabase_unavailable()
    return _workout_response(session, body)


@router.post(
    "/account/workouts/sync",
    response_model=WorkoutSessionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_same_origin)],
)
async def sync_workout(
    body: WorkoutSessionCreateRequest,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> WorkoutSessionResponse:
    try:
        session = await gateway.upsert_workout_session(
            user.access_token,
            str(user.id),
            {
                "id": body.id,
                "name": body.name,
                "started_at": body.started_at,
                "ended_at": body.ended_at,
                "notes": body.notes,
                "routine_id": str(body.routine_id) if body.routine_id else None,
                "exercises": [exercise.model_dump(mode="python") for exercise in body.exercises],
            },
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    if session is None:
        raise _supabase_unavailable()
    return _workout_response(session, body)


@router.delete(
    "/account/workouts/{session_id}",
    dependencies=[Depends(require_same_origin)],
)
async def delete_workout(
    session_id: str,
    user: CurrentUser,
    gateway: SupabaseDependency,
) -> dict[str, bool]:
    try:
        await gateway.delete_workout_session(
            user.access_token,
            str(user.id),
            session_id,
        )
    except (SupabaseRequestError, SupabaseUnavailableError) as error:
        raise _supabase_unavailable() from error
    return {"deleted": True}


async def _revoke_session(
    gateway: SupabaseGateway,
    access_token: str | None,
    refresh_token: str | None,
) -> None:
    if access_token:
        try:
            await gateway.sign_out(access_token)
            return
        except SupabaseRequestError as error:
            if error.status_code not in (400, 401):
                raise

    if not refresh_token:
        return

    try:
        session = await gateway.refresh_session(refresh_token)
    except SupabaseRequestError as error:
        if error.status_code in (400, 401):
            return
        raise

    renewed_access_token = session.get("access_token")
    if isinstance(renewed_access_token, str) and renewed_access_token:
        try:
            await gateway.sign_out(renewed_access_token)
        except SupabaseRequestError as error:
            if error.status_code not in (400, 401):
                raise


def _workout_response(
    session: Mapping[str, Any],
    body: WorkoutSessionCreateRequest,
) -> WorkoutSessionResponse:
    return WorkoutSessionResponse.model_validate(
        {
            **session,
            "name": body.name,
            "started_at": body.started_at,
            "ended_at": body.ended_at,
            "notes": body.notes,
            "routine_id": body.routine_id,
            "exercises": [
                {
                    "id": exercise.id or uuid4(),
                    "exercise_id": exercise.exercise_id,
                    "name": exercise.name,
                    "sets": [
                        {
                            "id": set_item.id or uuid4(),
                            "reps": set_item.reps,
                            "weight_kg": set_item.weight_kg,
                        }
                        for set_item in exercise.sets
                    ],
                }
                for exercise in body.exercises
            ],
        }
    )


def _has_session(auth_result: Mapping[str, Any]) -> bool:
    return all(
        isinstance(auth_result.get(field), str) and auth_result[field]
        for field in ("access_token", "refresh_token")
    )


def _public_user(value: Any) -> AuthenticatedUserResponse | None:
    if not isinstance(value, dict) or not value.get("id"):
        return None
    try:
        return AuthenticatedUserResponse(
            id=value["id"],
            email=value.get("email"),
        )
    except (TypeError, ValueError):
        return None


def _set_session_cookies(
    response: Response,
    session: Mapping[str, Any],
    settings: Settings,
) -> None:
    access_token = session.get("access_token")
    refresh_token = session.get("refresh_token")
    if not isinstance(access_token, str) or not access_token:
        raise _supabase_unavailable()
    if not isinstance(refresh_token, str) or not refresh_token:
        raise _supabase_unavailable()
    expires_in = session.get("expires_in", 3600)
    if not isinstance(expires_in, int) or expires_in <= 0:
        raise _supabase_unavailable()

    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=expires_in,
        path="/api",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=settings.refresh_cookie_max_age_seconds,
        path="/api",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )

def _rate_limited() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Demasiados intentos. Espera un momento antes de volver a intentarlo.",
    )


def _supabase_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="El servicio de datos no está disponible. Inténtalo nuevamente.",
    )


def _routine_write_error(error: SupabaseRequestError) -> HTTPException:
    if error.status_code == 404 and error.error_code == "P0002":
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró esta rutina.",
        )
    if error.status_code in (400, 403, 422):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Revisa los ejercicios seleccionados y vuelve a intentarlo.",
        )
    return _supabase_unavailable()
