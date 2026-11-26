"""Video discovery endpoints."""

from fastapi import APIRouter, Query
from typing import Optional

router = APIRouter()


@router.get("/discover")
async def discover_videos(
    category: Optional[str] = Query(None, description="Filter by category"),
    limit: int = Query(10, ge=1, le=100, description="Maximum number of results"),
):
    """Discover trending videos from multiple sources."""
    return {
        "message": "Discovery endpoint - results from active providers",
        "category": category,
        "limit": limit,
        "videos": [],
        "source_results": {},
    }


@router.get("/search")
async def search_videos(
    q: str = Query(..., description="Search query"),
    limit: int = Query(10, ge=1, le=100, description="Maximum results"),
):
    """Search videos by title, description, or tags."""
    return {
        "query": q,
        "limit": limit,
        "videos": [],
    }