"""Operational health checks."""
from datetime import datetime, timezone
from fastapi import APIRouter
from sqlalchemy import text
from app.db.base import get_engine
from app.services.cache import get_cache_service
from app.discovery.providers.registry import get_registry

router = APIRouter()

@router.get("/health")
def health_check():
    database = "up"
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        database = "down"
    cache = "up" if get_cache_service().is_available else "down"
    providers = get_registry().get_provider_status()
    status = "healthy" if database == "up" and cache == "up" else "degraded"
    return {"status": status, "service": "viral-video-discovery",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "database": database, "cache": cache, "providers_registered": len(providers)}
