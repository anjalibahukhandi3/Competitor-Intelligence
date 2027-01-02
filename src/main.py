import asyncio
from collections.abc import Awaitable
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
import structlog

from src.api.router import api_router
from src.config import settings
from src.core.error_alerts import start_error_alerts
from src.database import verify_db_connection, engine
from src.exceptions import (
    AppException,
    app_exception_handler,
    validation_exception_handler,
    generic_exception_handler,
)
from src.logging_config import setup_logging
from src.redis import redis_manager

# Setup Logging config
setup_logging(env=settings.env)
start_error_alerts()
logger = structlog.get_logger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handles startup and shutdown lifespan events for DB and Redis connections."""
    logger.info("Initializing Competitor Intelligence application...")
    
    if missing := settings.missing_service_keys:
        logger.warning("Checks and reports cannot work without these keys", missing=missing)

    # 1. Verify PostgreSQL Database connectivity
    try:
        await verify_db_connection()
    except Exception as e:
        logger.critical("PostgreSQL database is unreachable. App failed to start.")
        raise e
        
    # 2. Verify Redis connectivity
    try:
        redis_manager.init_pool(settings.redis.url)
        await redis_manager.verify_connection()
        app.state.redis = redis_manager.client
    except Exception as e:
        logger.critical("Redis is unreachable. App failed to start.")
        await redis_manager.close()
        raise e

    yield

    # Shutdown lifecycle
    logger.info("Shutting down application and cleaning up connections...")
    await redis_manager.close()
    await engine.dispose()
    logger.info("Application shutdown completed.")

# Instantiate FastAPI Core App
app = FastAPI(
    title=settings.project_name,
    description="Competitor monitoring platform with snapshot and AI-assisted change analysis",
    version="0.1.0",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    lifespan=lifespan,
)

# Register Custom Exception Handlers
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# Configure CORS Middlewares
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Set baseline browser security headers on API and health responses."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if not settings.is_development:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    return response

async def _is_reachable(check: Awaitable[None]) -> bool:
    """Runs one connection check. No answer within two seconds counts as unreachable."""
    try:
        async with asyncio.timeout(2):
            await check
    except Exception:  # noqa: BLE001 - every failure means the same here; the check logs it
        return False
    return True


# Root Endpoint
@app.get("/", tags=["Health"])
async def root_health_check(response: Response):
    """Reports whether the API can reach the database and Redis.

    Answers 503 when it cannot, so Docker and uptime monitors notice.
    """
    database_ok, redis_ok = await asyncio.gather(
        _is_reachable(verify_db_connection()),
        _is_reachable(redis_manager.verify_connection()),
    )
    healthy = database_ok and redis_ok
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "healthy" if healthy else "unhealthy",
        "database": "ok" if database_ok else "unreachable",
        "redis": "ok" if redis_ok else "unreachable",
        "app": settings.project_name,
        "env": settings.env
    }

# Include versioned routers (registered in src/api/router.py)
app.include_router(api_router)


