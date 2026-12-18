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
    limit: int = Query(60, ge=1, le=100),
    refresh: bool = Query(False, description="Force a fresh provider fetch"),
    db: Session = Depends(get_db),
):
    names = [x.strip() for x in providers.split(",") if x.strip()] if providers else None
    result = await discover_live(q or category, limit, db, names, force_refresh=refresh)
    return result


@router.get("/search")
async def search_videos(q: str = Query(..., min_length=2), limit: int = Query(60, ge=1, le=100),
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
        if name == "x":
            configured = True  # Public search-index fallback is available without API credentials.
            requirement = "Optional X_BEARER_TOKEN for official recent search; public indexed fallback works without it"
        elif name == "vimeo":
            configured = True
            requirement = "Optional VIMEO_ACCESS_TOKEN for official API search; public indexed fallback works without it"
        elif name == "pinterest":
            configured = True
            requirement = "Optional PINTEREST_ACCESS_TOKEN with pins:read and allowlisted partner-search access; public indexed fallback works without it"
        elif name == "dailymotion":
            configured = True
            requirement = None
        elif name == "linkedin":
            configured = True
            requirement = None
        elif name == "socialcrawl":
            configured = bool(getattr(provider, "api_key", ""))
            requirement = "SOCIALCRAWL_API_KEY"
        elif name == "youtube":
            configured = bool(getattr(provider, "api_key", None))
            requirement = "YOUTUBE_API_KEY"
        item = {**provider.get_source_information(), "configured": configured,
                "required_configuration": None if configured else requirement,
                "connection_state": "configured" if configured else "credentials_missing"}
        if name == "socialcrawl":
            item.update({
                "configured": bool(getattr(provider, "api_key", "")),
                "connection_state": "configured" if getattr(provider, "api_key", "") else "credentials_missing",
                "required_configuration": None if getattr(provider, "api_key", "") else "SOCIALCRAWL_API_KEY",
                "discovery_scope": "SocialCrawl public Instagram trending Reels/search and Facebook video search",
                "source_type": "third_party_public_social_api",
                "coverage_limitation": "Facebook public video search and Instagram public Reels/search through SocialCrawl; availability and platform restrictions still apply.",
            })
        if name in {"x", "vimeo", "pinterest", "dailymotion", "linkedin"}:
            item["api_credentials_configured"] = bool(getattr(provider, "api_token", None))
            item["source_type"] = "official_api_with_indexed_fallback" if name in {"x", "vimeo", "pinterest", "dailymotion"} else "indexed_public_search"
            item.setdefault("discovery_scope", "Public video posts indexed by search engines; official API used when credentials and permissions are available")
            item.setdefault("reels_discovery_supported", name in {"x", "pinterest"})
            item["required_configuration"] = requirement
            item.setdefault("connection_state", "configured" if configured else "indexed_search_available")
        result[name] = item
    return result
