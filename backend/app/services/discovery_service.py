"""Live multi-provider discovery, normalization and persistence."""
import logging
import re
import hashlib
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.discovery.providers.registry import get_registry
from app.models.video_models import Video, VideoSource
from app.discovery.base.provider import track_provider_health, ProviderResult
from app.services.scoring import calculate_video_score

logger = logging.getLogger(__name__)

# Cache service - will be initialized on first use
_cache_service = None

def get_cache_service():
    """Get or initialize the cache service."""
    global _cache_service
    if _cache_service is None:
        try:
            from app.services.cache import get_cache_service as _get_cache
            _cache_service = _get_cache()
        except Exception:
            pass
    return _cache_service


def _is_verified_video_candidate(item) -> bool:
    """Reject article, product and discussion URLs from the video gallery.

    This is URL/content-type validation, not proof that a remote video is playable.
    Platform APIs still need to provide the media-type metadata for ambiguous URLs.
    """
    raw_url = (getattr(item, "url", None) or "").strip()
    if not raw_url:
        return False
    parsed = urlparse(raw_url)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    path = parsed.path.lower()
    metadata = getattr(item, "source_metadata", None) or {}
    media_type = str(metadata.get("media_type") or metadata.get("media_product_type") or "").upper()
    explicit_video = bool(metadata.get("is_video") or metadata.get("is_native_reddit_video") or metadata.get("content_type") == "video"
                          or str(metadata.get("media_url") or "").lower().split("?")[0].endswith((".mp4", ".m3u8", ".mov", ".webm")))

    # Allow indexed search providers to pass through more broadly
    is_indexed_provider = metadata.get("discovery_method") == "public_search_index"

    # YouTube watch, Shorts, live and embed URLs.
    if host in {"youtube.com", "m.youtube.com", "music.youtube.com"}:
        return bool(parse_qs(parsed.query).get("v") or re.match(r"^/(shorts|live|embed)/[^/]+", path))
    if host == "youtu.be":
        return len(path.strip("/")) > 0

    # Instagram permalinks can use /reel/ or /p/. /p/ requires explicit VIDEO metadata.
    if host in {"instagram.com", "instagr.am"}:
        # Indexed search: accept any /reel/, /reels/, /tv/, /p/ paths
        if is_indexed_provider:
            # Accept all video-related paths for indexed search
            return bool(re.match(r"^/(reel|reels|tv)/[^/]+", path) or re.match(r"^/p/[^/]+", path))
        return bool(re.match(r"^/(reel|reels|tv)/[^/]+", path) or
                    (re.match(r"^/p/[^/]+", path) and (media_type in {"VIDEO", "REELS"} or explicit_video)))

    # Facebook video surfaces. Generic Page post permalinks require video attachment metadata.
    if host == "fb.watch":
        return True
    if host in {"facebook.com", "m.facebook.com", "web.facebook.com"}:
        # Indexed search: accept /watch/ paths more broadly
        if is_indexed_provider:
            return bool(re.match(r"^/(watch|reel|reels)/", path) or re.search(r"/videos?/\d+", path))
        return bool(re.match(r"^/(watch|reel|reels)/", path) or
                    re.search(r"/videos?/\d+", path) or
                    ("/posts/" in path and (explicit_video or "VIDEO" in media_type)))

    # Other recognized video platforms.
    if host == "tiktok.com" or host.endswith(".tiktok.com"):
        return bool(re.search(r"/video/\d+", path))
    if host == "vimeo.com" or host.endswith(".vimeo.com"):
        return bool(re.match(r"^/\d+", path))
    if host == "dailymotion.com" or host.endswith(".dailymotion.com"):
        return bool(re.match(r"^/video/", path))
    if host == "twitch.tv" or host.endswith(".twitch.tv"):
        return "/clip/" in path or host == "clips.twitch.tv"
    if host == "x.com" or host == "twitter.com":
        return bool(re.search(r"/status/\d+", path) and explicit_video)
    if host == "reddit.com" or host.endswith(".reddit.com") or host == "redd.it":
        return explicit_video or bool(metadata.get("reddit_video_url"))
    if explicit_video:
        return parsed.scheme == "https" and bool(host)
    return False


def _naive_utc(value):
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def video_to_api(video, db_id=None):
    metadata = video.source_metadata or {}
    views = video.view_count
    likes = video.like_count
    comments = video.comment_count
    # A transparent heuristic score; no synthetic engagement data is created.
    score_record = Video(title=video.title, original_url=video.url,
        verified_view_count=views, verified_like_count=likes,
        verified_comment_count=comments, published_at=_naive_utc(video.published_at),
        status="partially_verified", verification_confidence=0.75)
    viral_score = round(calculate_video_score(score_record, cross_source_signals=max(1, len(metadata.get("source_providers", [])))).total_score, 1)
    return {
        "id": db_id,
        "title": video.title,
        "description": video.description,
        "original_url": video.url,
        "thumbnail_url": video.thumbnail_url,
        "creator_name": video.creator_name,
        "source_platform": video.platform or metadata.get("provider", "unknown"),
        "category": video.category,
        "tags": video.tags or [],
        "published_at": video.published_at.isoformat() if video.published_at else None,
        "verified_view_count": views,
        "verified_like_count": likes,
        "verified_comment_count": comments,
        "viral_score": viral_score,
        "ranking_position": None,
        "trending_rank": None,
        "verification_confidence": 0.75 if metadata.get("provider") else 0.0,
        "status": "partially_verified",
        "source_metadata": metadata,
        "viral_score_basis": "source-reported current metrics and recency; historical growth may be unavailable",
    }


def persist_video(db: Session, item):
    url = item.url.strip()
    if not url:
        return None
    row = db.query(Video).filter(Video.original_url == url).one_or_none()
    values = {
        "title": item.title[:500],
        "description": item.description,
        "thumbnail_url": item.thumbnail_url,
        "creator_name": item.creator_name,
        "source_platform": item.platform or (item.source_metadata or {}).get("provider"),
        "category": item.category,
        "tags": item.tags or [],
        "published_at": _naive_utc(item.published_at),
        "verified_view_count": item.view_count,
        "verified_like_count": item.like_count,
        "verified_comment_count": item.comment_count,
        "status": "partially_verified",
        "verification_confidence": 0.75 if item.source_metadata else 0.0,
    }
    if row is None:
        row = Video(original_url=url, **values)
        db.add(row)
    else:
        for key, value in values.items():
            if key in {"status", "verification_confidence"}:
                continue
            if value is not None:
                setattr(row, key, value)
        # Mark this record as recently discovered even if its source publish date
        # is old and even if the provider returned no changed descriptive fields.
        row.updated_at = datetime.utcnow()
    db.flush()
    metadata = item.source_metadata or {}
    source_records = metadata.get("source_records") or [{
        "provider_name": metadata.get("provider") or item.platform or "unknown",
        "source_metadata": metadata,
    }]
    for source in source_records:
        provider_name = source.get("provider_name") or "unknown"
        source_exists = db.query(VideoSource).filter(
            VideoSource.video_id == row.id,
            VideoSource.provider_name == provider_name,
            VideoSource.source_url == url,
        ).first()
        source_payload = source.get("source_metadata") or metadata
        if not source_exists:
            db.add(VideoSource(video_id=row.id, provider_name=provider_name, source_url=url,
                source_metadata=source_payload,
                is_primary=(provider_name == (metadata.get("provider") or item.platform))))
        else:
            # Refresh provider metadata as well as the video row. Media-type fields
            # (REELS/SHORTS/VIDEO) must survive a DB round-trip and may change over time.
            source_exists.source_metadata = source_payload
            source_exists.is_primary = provider_name == (metadata.get("provider") or item.platform)
    db.flush()
    return row


def _database_video_to_api(row):
    """Serialize a previously discovered video without contacting providers."""
    metadata = {}
    source_records = []
    for source in row.sources or []:
        source_metadata = source.source_metadata or {}
        source_records.append({
            "provider_name": source.provider_name,
            "source_metadata": source_metadata,
        })
        # Keep provider-specific media type fields available to the reels filter.
        for key, value in source_metadata.items():
            metadata.setdefault(key, value)
    metadata["source_records"] = source_records
    metadata["source_providers"] = list(dict.fromkeys(x["provider_name"] for x in source_records))
    score_record = Video(
        title=row.title,
        original_url=row.original_url,
        verified_view_count=row.verified_view_count,
        verified_like_count=row.verified_like_count,
        verified_comment_count=row.verified_comment_count,
        published_at=row.published_at,
        status=row.status,
        verification_confidence=row.verification_confidence,
    )
    score = round(calculate_video_score(
        score_record, cross_source_signals=max(1, len(metadata["source_providers"]))
    ).total_score, 1)
    return {
        "id": row.id,
        "title": row.title,
        "description": row.description,
        "original_url": row.original_url,
        "thumbnail_url": row.thumbnail_url,
        "creator_name": row.creator_name,
        "source_platform": row.source_platform or "unknown",
        "category": row.category,
        "tags": row.tags or [],
        "published_at": row.published_at.isoformat() if row.published_at else None,
        "verified_view_count": row.verified_view_count,
        "verified_like_count": row.verified_like_count,
        "verified_comment_count": row.verified_comment_count,
        "viral_score": score,
        "ranking_position": None,
        "trending_rank": None,
        "verification_confidence": row.verification_confidence or 0.0,
        "status": row.status,
        "source_metadata": metadata,
    }


async def discover_live(
    query: Optional[str],
    limit: int,
    db: Optional[Session] = None,
    provider_names: Optional[list[str]] = None,
    force_refresh: bool = False,
    prefer_database: bool = False,
):
    from app.core.config import settings

    # Trending feed is persistent: serve PostgreSQL first and only contact external
    # providers on explicit refresh or when the database has no discovered records.
    if prefer_database and db is not None and not force_refresh and not query and not provider_names:
        cached_rows = (
            db.query(Video)
            # Recently fetched/refreshed records must remain visible even when their
            # original publish date is old or missing. updated_at is our durable
            # discovery recency signal; published_at is only a secondary sort.
            .order_by(Video.updated_at.desc(), Video.published_at.desc().nullslast(), Video.id.desc())
            .limit(limit)
            .all()
        )
        if cached_rows:
            newest = max((row.updated_at for row in cached_rows if row.updated_at), default=None)
            return {
                "videos": [_database_video_to_api(row) for row in cached_rows],
                "count": len(cached_rows),
                "source_results": {"database": {"success": True, "count": len(cached_rows)}},
                "query": None,
                "generated_at": newest.isoformat() if newest else datetime.utcnow().isoformat(),
                "cache_status": "database",
                "persistence": {"enabled": True, "success": True, "saved_count": len(cached_rows), "error": None},
                "last_fetched_at": newest.isoformat() if newest else None,
            }

    # Redis is an acceleration layer, not the source of truth. Explicit refresh
    # always bypasses it and performs a provider fetch.
    
    cache = get_cache_service()
    cache_key = f"discovery:{query or 'trending'}:{limit}:{','.join(provider_names or [])}"
    if not force_refresh and cache and hasattr(cache, 'is_available') and cache.is_available:
        cached = await cache.get(cache_key)
        if cached:
            cached["cache_status"] = "redis"
            logger.debug(f"Cache hit for {cache_key}")
            return cached

    registry = get_registry()
    providers = registry.get_active_providers()
    if provider_names:
        wanted = {name.lower() for name in provider_names}
        providers = [p for p in providers if p.provider_name.lower() in wanted]

    import asyncio
    async def run(provider):
        try:
            # Bound each external integration independently. A slow search index must
            # never hold the entire discovery/search request open.
            try:
                result = await asyncio.wait_for(
                    provider.discover_videos(query=query, limit=limit),
                    timeout=float(getattr(provider, "request_timeout_seconds", 9)),
                )
            except asyncio.TimeoutError:
                message = "Provider timed out after 9 seconds"
                track_provider_health(provider, False, message)
                return provider.provider_name, ProviderResult(
                    success=False, provider_name=provider.provider_name, error_message=message
                )
            track_provider_health(provider, result.success, result.error_message)
            return provider.provider_name, result
        except Exception as exc:
            logger.exception("Provider %s failed", provider.provider_name)
            return provider.provider_name, None
    results = await asyncio.gather(*(run(p) for p in providers))
    all_items = []
    source_results = {}
    for name, result in results:
        if result is None:
            source_results[name] = {"success": False, "count": 0, "error": "Provider execution failed"}
            continue
        accepted = []
        rejected = 0
        if result.success:
            for item in result.videos:
                if not _is_verified_video_candidate(item):
                    rejected += 1
                    continue
                item.source_metadata = dict(item.source_metadata or {})
                item.source_metadata.setdefault("provider", name)
                accepted.append(item)
                all_items.append(item)
        source_results[name] = {
            "success": bool(result.success and accepted),
            "count": len(accepted),
            "raw_count": len(result.videos),
            "rejected_non_video_count": rejected,
            "error": result.error_message or (
                f"Rejected {rejected} non-video/article result(s)." if rejected and not accepted else None
            ),
        }
    grouped = {}
    for item in all_items:
        if item.url:
            grouped.setdefault(item.url.rstrip("/"), []).append(item)
    items = []
    for url, matches in grouped.items():
        primary = matches[0]
        source_records = []
        for match in matches:
            metadata = dict(match.source_metadata or {})
            source_records.append({"provider_name": metadata.get("provider") or match.platform or "unknown",
                                   "source_metadata": metadata})
        primary.source_metadata = dict(primary.source_metadata or {})
        primary.source_metadata["source_records"] = source_records
        primary.source_metadata["source_providers"] = list(dict.fromkeys(x["provider_name"] for x in source_records))
        items.append(primary)
        if len(items) >= limit:
            break
    db_ids = {}
    persistence = {"enabled": db is not None, "success": db is None or not items, "saved_count": 0, "error": None}
    if db is not None and items:
        try:
            for item in items:
                row = persist_video(db, item)
                if row:
                    db_ids[item.url] = row.id
                    persistence["saved_count"] += 1
            db.commit()
            persistence["success"] = True
        except Exception as exc:
            db.rollback()
            persistence["success"] = False
            persistence["error"] = str(exc)[:500]
            logger.exception("Could not persist discovery results")

    # PostgreSQL is the source of truth. After a successful refresh, return the
    # same DB-backed feed that Home/Trending will read on the next navigation,
    # rather than a transient provider-only response.
    if db is not None:
        # Even when every provider fails or returns zero results, keep the durable
        # feed visible. A failed refresh must never replace a populated DB feed
        # with an empty transient response.
        persisted_rows = (
            db.query(Video)
            .order_by(Video.updated_at.desc(), Video.published_at.desc().nullslast(), Video.id.desc())
            .limit(limit)
            .all()
        )
        output = [_database_video_to_api(row) for row in persisted_rows]
        if persistence["success"]:
            cache_status = "database_refreshed" if force_refresh and items else "database"
        else:
            cache_status = "database_fallback_after_persistence_error"
    else:
        output = [video_to_api(item, db_ids.get(item.url)) for item in items]
        output.sort(key=lambda v: (v["verified_view_count"] is not None, v["verified_view_count"] or 0,
                                   v["published_at"] or ""), reverse=True)
        cache_status = "refreshed_unpersisted" if force_refresh and db is not None else ("refreshed" if force_refresh else "live")

    result = {"videos": output, "count": len(output), "source_results": source_results,
            "query": query, "generated_at": datetime.utcnow().isoformat(),
            "cache_status": cache_status, "persistence": persistence}

    # Cache the result
    if cache and hasattr(cache, 'is_available') and cache.is_available:
        try:
            await cache.set(cache_key, result, ttl=settings.TRENDING_CACHE_TTL_SECONDS)
        except Exception as e:
            logger.debug(f"Cache set failed: {e}")

    return result
