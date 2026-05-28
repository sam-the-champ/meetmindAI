"""
MeetMind - AI Meeting Intelligence Platform
Main FastAPI application entry point.
"""

import asyncio
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.core.config import settings
from app.db.database import create_tables
from app.core.websocket_manager import manager

logger = structlog.get_logger()


async def start_redis_relay():
    try:
        await manager.start_redis_subscriber()
    except Exception as exc:
        logger.warning("Redis pub/sub relay unavailable", error=str(exc))


async def lifespan(app: FastAPI):
    """Application startup and shutdown."""
    logger.info("MeetMind starting up", env=settings.APP_ENV)

    # Create DB tables
    await create_tables()

    # Start Redis pub/sub relay for WebSocket broadcasting
    relay_task = asyncio.create_task(start_redis_relay())

    logger.info("MeetMind ready")
    yield

    relay_task.cancel()
    logger.info("MeetMind shutting down")


app = FastAPI(
    title="MeetMind API",
    description="AI Meeting Intelligence Platform",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

# ─── Middleware ────────────────────────────────────────────────────────────────

cors_options = {
    "allow_origins": settings.cors_origins,
    "allow_credentials": True,
    "allow_methods": ["*"],
    "allow_headers": ["*"],
}
if settings.APP_ENV == "development" or settings.DEBUG:
    cors_options["allow_origin_regex"] = r".*"

app.add_middleware(CORSMiddleware, **cors_options)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)

# ─── Sentry (production monitoring) ───────────────────────────────────────────
if settings.SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        integrations=[FastApiIntegration(), SqlalchemyIntegration()],
        traces_sample_rate=0.2,
        environment=settings.APP_ENV,
    )

# ─── Prometheus metrics ───────────────────────────────────────────────────────
try:
    from prometheus_fastapi_instrumentator import Instrumentator
    Instrumentator().instrument(app).expose(app, endpoint="/metrics")
except ImportError:
    pass

# ─── Routers ──────────────────────────────────────────────────────────────────
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.meetings import router as meetings_router
from app.api.v1.endpoints.ai import router as ai_router
from app.api.v1.endpoints.org import router as org_router
from app.api.v1.endpoints.websockets import router as ws_router

PREFIX = settings.API_V1_STR

app.include_router(auth_router, prefix=PREFIX)
app.include_router(meetings_router, prefix=PREFIX)
app.include_router(ai_router, prefix=PREFIX)
app.include_router(org_router, prefix=PREFIX)
app.include_router(ws_router)  # WS routes at root level


@app.get("/health")
async def health_check():
    from app.db.database import check_db_connection
    from app.core.redis_client import get_redis
    try:
        await check_db_connection()
        r = await get_redis()
        await r.ping()
        return {"status": "healthy", "db": "ok", "redis": "ok"}
    except Exception as e:
        return {"status": "degraded", "error": str(e)}
