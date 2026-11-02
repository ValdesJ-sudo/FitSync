from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request, Response
from fastapi.exception_handlers import http_exception_handler

from app.api.v1.router import api_router
from app.api.deps import InvalidSessionError, clear_session_cookies
from app.core.config import Settings, get_settings
from app.db.supabase_gateway import SupabaseGateway


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configured_settings = settings or get_settings()
        app.state.settings = configured_settings
        gateway = SupabaseGateway(configured_settings)
        app.state.supabase = gateway
        try:
            yield
        finally:
            await gateway.close()

    app = FastAPI(title="FitSync API", version="0.1.0", lifespan=lifespan)

    @app.exception_handler(InvalidSessionError)
    async def invalid_session_handler(
        request: Request,
        error: InvalidSessionError,
    ) -> Response:
        response = await http_exception_handler(request, error)
        clear_session_cookies(
            response,
            request.app.state.settings.cookie_secure,
        )
        return response

    if settings is not None:
        app.state.settings = settings
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()