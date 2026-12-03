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
    refresh: bool = Query(False, description="Force a fresh provider fetch"),
    db: Session = Depends(get_db),
):
    names = [x.strip() for x in providers.split(",") if x.strip()] if providers else None
    result = await discover_live(q or category, limit, db, names, force_refresh=refresh)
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
        elif name == "youtube":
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
        if name == "facebook_indexed":
            item.update({
                "configured": True,
                "connection_state": "indexed_search_available",
                "discovery_scope": "Worldwide publicly indexed Facebook video URLs",
                "discovery_method": "public_search_index",
                "requires_page_ids": False,
                "requires_facebook_access_token": False,
                "coverage_limitation": (
                    "Search-index coverage only: results depend on public pages indexed by search engines; "
                    "not a complete Facebook feed and not guaranteed real-time."
                ),
                "source_type": "indexed_public_search",
            })
        if name == "instagram_indexed":
            item.update({
                "configured": True,
                "connection_state": "indexed_search_available",
                "discovery_scope": "Worldwide publicly indexed Instagram Reel/video URLs",
                "discovery_method": "public_search_index",
                "requires_page_ids": False,
                "requires_instagram_access_token": False,
                "coverage_limitation": (
                    "Search-index coverage only: results depend on public pages indexed by search engines; "
                    "not a complete Instagram feed and not guaranteed real-time."
                ),
                "source_type": "indexed_public_search",
            })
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
                "discovery_scope": "Authorized third-party public Pages only (Graph API)",
                "source_type": "meta_graph_api_authorized_pages",
                "global_discovery_available": False,
                "video_discovery_method": "Page feed video attachments",
                "reels_discovery_supported": False,
                "limitation": "Optional authorized-Page integration only. Requires Meta Page Public Content Access approval and explicit Page IDs. No global Facebook trending-video feed is available via Graph API.",
                "last_error_code": getattr(provider, "last_error_code", None),
                "last_error_type": getattr(provider, "last_error_type", None),
                "last_error_message": getattr(provider, "last_error_message", None),
            })
        if name == "instagram":
            has_token = bool(getattr(provider, "access_token", None))
            has_user_id = bool(getattr(provider, "user_id", None))
            item.update({
                "configured": has_token and has_user_id,
                "connection_state": "configured" if (has_token and has_user_id) else "credentials_missing",
                "required_configuration": None if (has_token and has_user_id) else "INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_USER_ID (professional account)",
                "discovery_scope": "Authorized professional account hashtag search",
                "source_type": "meta_graph_api_authorized_hashtags",
                "global_discovery_available": False,
                "video_discovery_method": "Hashtag recent_media (VIDEO + REELS)",
                "reels_discovery_supported": True,
                "limitation": "Requires Instagram professional account with hashtag search permissions. Cannot discover arbitrary public Reels without approval.",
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
