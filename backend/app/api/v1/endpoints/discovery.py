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
            has_token = bool(getattr(provider, "access_token", None))
            target_count = len(getattr(provider, "page_ids", []))
            configured = has_token and target_count > 0
            requirement = (
                "FACEBOOK_ACCESS_TOKEN" if not has_token else
                "FACEBOOK_PUBLIC_PAGE_IDS (approved third-party Page IDs)" if target_count == 0 else None
            )
        item = {**provider.get_source_information(), "configured": configured,
                "required_configuration": None if configured else requirement,
                "connection_state": (
                    getattr(provider, "connection_state", "configured") if name == "facebook" else
                    "configured" if configured else "credentials_missing"
                )}
        if name == "facebook":
            has_token = bool(getattr(provider, "access_token", None))
            target_count = len(getattr(provider, "page_ids", []))
            state = getattr(provider, "connection_state", None) or (
                "credentials_missing" if not has_token else "no_public_targets" if target_count == 0 else "configured"
            )
            item.update({
                "configured": has_token and target_count > 0,
                "connection_state": state,
                "required_configuration": (
                    "FACEBOOK_ACCESS_TOKEN" if not has_token else
                    "FACEBOOK_PUBLIC_PAGE_IDS (approved third-party Page IDs)" if target_count == 0 else None
                ),
                "target_count": target_count,
                "excluded_own_page_count": len(getattr(provider, "excluded_own_page_ids", [])),
                "discovery_scope": "Authorized third-party public Pages only",
                "video_discovery_method": "Page feed video attachments",
                "reels_discovery_supported": False,
                "limitation": "Requires Meta Page Public Content Access approval. No global Facebook trending-video feed is available via Graph API. The Page VideoReels edge is not readable for Reel discovery.",
                "last_error_code": getattr(provider, "last_error_code", None),
                "last_error_type": getattr(provider, "last_error_type", None),
                "last_error_message": getattr(provider, "last_error_message", None),
            })
        result[name] = item
    return result
