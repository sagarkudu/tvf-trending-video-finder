"""Trending endpoint backed by live discovery providers."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db.base import get_db
from app.services.discovery_service import discover_live

router = APIRouter()

@router.get("/trending")
async def get_trending_videos(limit: int = Query(30, ge=1, le=100), db: Session = Depends(get_db)):
    """Fetch current popular videos from configured live providers."""
    return await discover_live(None, limit, db)
