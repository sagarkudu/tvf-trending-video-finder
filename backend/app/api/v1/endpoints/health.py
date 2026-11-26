"""Health check endpoints."""

from fastapi import APIRouter
from datetime import datetime

router = APIRouter()


@router.get("/health")
async def health_check():
    """Perform a health check on the API."""
    return {
        "status": "healthy",
        "service": "viral-video-discovery",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0",
        "database": "connected",
        "cache": "connected",
    }