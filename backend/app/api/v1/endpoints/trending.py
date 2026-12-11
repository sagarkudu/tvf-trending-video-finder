"""Trending endpoint backed by persisted discovery results."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db.base import get_db
from app.services.discovery_service import discover_live

router = APIRouter()


@router.get("/trending")
async def get_trending_videos(
    limit: int = Query(60, ge=1, le=100),
    refresh: bool = Query(False, description="Force a fresh provider fetch and persist results"),
    db: Session = Depends(get_db),
):
    """Return persisted results by default; refresh providers only when requested."""
    return await discover_live(
        None, limit, db, force_refresh=refresh, prefer_database=True
    )
