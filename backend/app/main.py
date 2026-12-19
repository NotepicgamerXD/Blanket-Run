"""FastAPI application factory with all core configuration."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.exceptions import register_exception_handlers
from app.api.v1.auth import router as auth_router
from app.api.v1.health import router as health_router
from app.allocations.api import router as allocations_router
from app.core.config import settings
from app.core.database import close_db, init_db
from app.core.logging import configure_logging, get_logger
from app.deliveries.api import router as deliveries_router
from app.donations.api import router as donations_router
from app.inventory.api import router as inventory_router
from app.optimization.api.runs import router as optimization_router
from app.requests.api import router as requests_router
from app.storage.api import router as storage_router
from app.volunteers.api import router as volunteers_router

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    configure_logging()
    logger.info("application_starting", app_name=settings.app_name, env=settings.app_env)

    try:
        await init_db()
        logger.info("database_connected")
    except Exception as e:
        logger.error("database_connection_failed", error=str(e))
        if settings.is_production:
            raise

    # Validate production configuration
    try:
        settings.validate_production_config()
        logger.info("production_config_validated")
    except ValueError as e:
        logger.warning("production_config_incomplete", error=str(e))
        if settings.is_production:
            raise

    # Start allocation scheduler
    from app.allocations.scheduler import start_scheduler
    from app.core.database import SessionFactory
    scheduler = await start_scheduler(SessionFactory)
    logger.info("allocation_scheduler_started")

    yield

    # Shutdown
    logger.info("application_shutting_down")
    from app.allocations.scheduler import stop_scheduler
    await stop_scheduler()
    await close_db()
    logger.info("database_disconnected")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
    )

    # CORS configuration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin]
        if isinstance(settings.frontend_origin, str)
        else settings.frontend_origin.split(","),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-Organization-ID",
            "X-Request-ID",
        ],
        expose_headers=["X-Request-ID"],
    )

    # Register exception handlers
    register_exception_handlers(app)

    # Include routers
    app.include_router(health_router, prefix=settings.api_v1_prefix)
    app.include_router(auth_router, prefix=settings.api_v1_prefix)
    app.include_router(optimization_router, prefix=settings.api_v1_prefix)
    app.include_router(allocations_router, prefix=settings.api_v1_prefix)
    app.include_router(volunteers_router, prefix=settings.api_v1_prefix)
    app.include_router(deliveries_router, prefix=settings.api_v1_prefix)
    app.include_router(inventory_router, prefix=settings.api_v1_prefix)
    app.include_router(requests_router, prefix=settings.api_v1_prefix)
    app.include_router(donations_router, prefix=settings.api_v1_prefix)
    app.include_router(storage_router, prefix=settings.api_v1_prefix)

    @app.get("/")
    async def root() -> dict[str, str]:
        return {"name": settings.app_name, "status": "running", "docs": "/docs"}

    return app


app = create_app()