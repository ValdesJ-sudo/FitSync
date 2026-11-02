from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, Response, status

from app.db.supabase_gateway import (
    SupabaseGateway,
    SupabaseRequestError,
    SupabaseUnavailableError,
)

ACCESS_COOKIE = "fitsync_access"
REFRESH_COOKIE = "fitsync_refresh"


class InvalidSessionError(HTTPException):
    def __init__(self, detail: str) -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
        )


def clear_session_cookies(response: Response, secure: bool) -> None:
    for name in (ACCESS_COOKIE, REFRESH_COOKIE):
        response.delete_cookie(
            name,
            path="/api",
            secure=secure,
            httponly=True,
            samesite="lax",
        )


@dataclass(frozen=True)
class AuthenticatedUser:
    id: UUID
    access_token: str
    email: str | None


def get_supabase_gateway(request: Request) -> SupabaseGateway:
    return request.app.state.supabase


def require_same_origin(request: Request) -> None:
    allowed_origins = {
        origin.strip().rstrip("/")
        for origin in request.app.state.settings.app_allowed_origins.split(",")
        if origin.strip()
    }
    origin = request.headers.get("origin", "").rstrip("/")
    if not origin or origin not in allowed_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origen de solicitud no permitido.",
        )


async def get_current_user(
    request: Request,
    response: Response,
    gateway: Annotated[SupabaseGateway, Depends(get_supabase_gateway)],
) -> AuthenticatedUser:
    access_token = request.cookies.get(ACCESS_COOKIE)
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    user: dict[str, object] | None = None

    if access_token:
        try:
            user = await gateway.get_user(access_token)
        except SupabaseRequestError as error:
            if error.status_code == 429:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Se alcanzó el límite de validaciones. Inténtalo más tarde.",
                ) from error
            if error.status_code >= 500:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="No fue posible validar la sesión.",
                ) from error
        except SupabaseUnavailableError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="No fue posible validar la sesión.",
            ) from error

    if user is None and not refresh_token:
        if access_token:
            raise InvalidSessionError(
                "La sesión no es válida. Inicia sesión nuevamente."
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inicia sesión para continuar.",
        )

    try:
        if user is None:
            session = await gateway.refresh_session(refresh_token)
            access_token = session.get("access_token")
            refreshed_token = session.get("refresh_token", refresh_token)
            expires_in = session.get("expires_in", 3600)
            if (
                not isinstance(access_token, str)
                or not access_token
                or not isinstance(refreshed_token, str)
                or not refreshed_token
                or not isinstance(expires_in, int)
                or expires_in <= 0
            ):
                raise SupabaseUnavailableError
            response.set_cookie(
                ACCESS_COOKIE,
                access_token,
                max_age=expires_in,
                path="/api",
                secure=request.app.state.settings.cookie_secure,
                httponly=True,
                samesite="lax",
            )
            response.set_cookie(
                REFRESH_COOKIE,
                refreshed_token,
                max_age=request.app.state.settings.refresh_cookie_max_age_seconds,
                path="/api",
                secure=request.app.state.settings.cookie_secure,
                httponly=True,
                samesite="lax",
            )
            user_data = session.get("user")
            if not isinstance(user_data, dict):
                user_data = await gateway.get_user(access_token)
            user = user_data

        try:
            user_id = UUID(str(user["id"]))
        except (KeyError, ValueError) as error:
            raise InvalidSessionError(
                "La sesión no es válida. Inicia sesión nuevamente."
            ) from error
        email = user.get("email")
        return AuthenticatedUser(
            id=user_id,
            access_token=access_token or "",
            email=email if isinstance(email, str) else None,
        )
    except SupabaseRequestError as error:
        if error.status_code == 429:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Se alcanzó el límite de validaciones. Inténtalo más tarde.",
            ) from error
        if error.status_code >= 500:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="No fue posible validar la sesión.",
            ) from error
        raise InvalidSessionError(
            "La sesión no es válida. Inicia sesión nuevamente."
        ) from error
    except SupabaseUnavailableError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No fue posible validar la sesión.",
        ) from error


CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]
SupabaseDependency = Annotated[SupabaseGateway, Depends(get_supabase_gateway)]