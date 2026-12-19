from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import db_manager
from app.core.exceptions import (
    AppException,
    HTTPException,
    app_exception_handler,
    http_exception_handler,
)
from app.core.logging import CorrelationIdMiddleware, setup_logging
from app.api.v1.router import api_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    setup_logging()
    db_manager.initialize()
    yield
    await db_manager.close()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version='0.1.0',
        description='Blanket Run - Humanitarian Resource Coordination Platform',
        docs_url='/docs' if settings.is_local else None,
        redoc_url='/redoc' if settings.is_local else None,
        openapi_url=f'{settings.API_V1_PREFIX}/openapi.json' if settings.is_local else None,
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.FRONTEND_ORIGIN] if not settings.is_local else ['*'],
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )

    # Correlation ID middleware
    app.add_middleware(CorrelationIdMiddleware)

    # Exception handlers
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)

    # Include API router
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get('/health', tags=['health'])
    async def health_check() -> dict[str, str]:
        return {'status': 'healthy'}

    @app.get('/ready', tags=['health'])
    async def readiness_check() -> dict[str, str]:
        # TODO: Add database connectivity check
        return {'status': 'ready'}

    return app


app = create_app()
