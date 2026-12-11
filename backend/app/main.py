"""FastAPI application entry point for Viral Video Discovery Platform."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from datetime import datetime
import os

from app.core.config import settings
from app.core.logging import setup_logging
from app.discovery.providers import register_all_providers
from app.discovery.providers.registry import get_registry

# Import routers
from app.api.v1.endpoints import (
    health,
    trending,
    videos,
    categories,
    insights,
    discovery,
    sources,
    workflow,
    media,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Setup logging first
    log_level = os.getenv("LOG_LEVEL", "INFO")
    log_dir = os.getenv("LOG_DIR", "/app/logs")
    max_days = int(os.getenv("LOG_MAX_DAYS", "30"))
    setup_logging(log_level=log_level, log_dir=log_dir, max_days=max_days)
    import logging
    logger = logging.getLogger(__name__)

    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    try:
        from app.db.base import init_db
        init_db()
        logger.info("Database initialized")
    except Exception as exc:
        logger.error(f"Database initialization failed: {exc}")

    # Initialize cache
    try:
        from app.services.cache import init_cache
        await init_cache()
        from app.services.cache import get_cache_service
        if get_cache_service().is_available:
            logger.info("Cache connected")
        else:
            logger.warning("Cache unavailable; running without cache")
    except Exception as e:
        logger.warning(f"Cache connection failed: {e}")

    # Register discovery providers
    try:
        registry = get_registry()
        register_all_providers(registry, config=getattr(settings, 'PROVIDER_CONFIG', None))
        provider_names = list(registry.get_all_providers().keys())
        logger.info(f"Discovery providers registered: {provider_names}")
    except Exception as e:
        logger.error(f"Provider registration failed: {e}")

    yield

    logger.info("Shutting down...")
    try:
        from app.services.cache import close_cache
        await close_cache()
        logger.info("Cache disconnected")
    except Exception:
        pass

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered multi-source viral video discovery platform",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check
@app.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": "AI-powered multi-source viral video discovery platform",
        "api_version": "v1",
        "docs_url": "/docs" if settings.DEBUG else None,
    }


# Include routers
app.include_router(health.router, prefix=settings.API_V1_STR, tags=["health"])
app.include_router(trending.router, prefix=settings.API_V1_STR, tags=["trending"])
app.include_router(videos.router, prefix=settings.API_V1_STR, tags=["videos"])
app.include_router(categories.router, prefix=settings.API_V1_STR, tags=["categories"])
app.include_router(insights.router, prefix=settings.API_V1_STR, tags=["insights"])
app.include_router(discovery.router, prefix=settings.API_V1_STR, tags=["discovery"])
app.include_router(sources.router, prefix=settings.API_V1_STR, tags=["sources"])
app.include_router(workflow.router, prefix=settings.API_V1_STR, tags=["workflow"])
app.include_router(media.router, prefix=settings.API_V1_STR, tags=["media"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.DEBUG)