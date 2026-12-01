"""Live discovery and search endpoints. No sample/mock data is returned."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db.base import get_db
from app.services.discovery_service import discover_live
from app.discovery.providers.registry import get_registry

router = APIRouter()


@router.get("/discover")
async def discover_videos(
    q: Optional[str] = Query(None, description="Optional discovery keyword"),
    category: Optional[str] = Query(None),
    providers: Optional[str] = Query(None, description="Comma-separated provider IDs"),
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    names = [x.strip() for x in providers.split(",") if x.strip()] if providers else None
    result = await discover_live(q or category, limit, db, names)
    return result


@router.get("/search")
async def search_videos(q: str = Query(..., min_length=2), limit: int = Query(30, ge=1, le=100),
                        providers: Optional[str] = Query(None), db: Session = Depends(get_db)):
    names = [x.strip() for x in providers.split(",") if x.strip()] if providers else None
    return await discover_live(q, limit, db, names)


@router.get("/providers/status")
async def provider_status():
    registry = get_registry()
    result = {}
    for name, provider in registry.get_all_providers().items():
        configured = True
        requirement = None
        if name == "youtube":
            configured = bool(getattr(provider, "api_key", None))
            requirement = "YOUTUBE_API_KEY"
        elif name == "instagram":
            configured = bool(getattr(provider, "access_token", None) and getattr(provider, "user_id", None))
            requirement = "INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_USER_ID"
        elif name == "facebook":
            configured = bool(getattr(provider, "access_token", None) and getattr(provider, "page_ids", []))
            requirement = "FACEBOOK_ACCESS_TOKEN and FACEBOOK_PAGE_IDS"
        result[name] = {**provider.get_source_information(), "configured": configured,
                        "required_configuration": None if configured else requirement,
                        "connection_state": "configured" if configured else "credentials_missing"}
    return result
