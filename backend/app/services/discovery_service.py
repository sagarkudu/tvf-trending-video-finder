"""Live multi-provider discovery, normalization and persistence."""
import logging
import os
from datetime import timedelta
import re
import hashlib
from urllib.parse import urlparse, parse_qs
from html import unescape
from bs4 import BeautifulSoup
from datetime import datetime, timezone
from typing import Optional
from types import SimpleNamespace
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from app.discovery.providers.registry import get_registry
from app.models.video_models import Video, VideoSource
from app.discovery.base.provider import track_provider_health, ProviderResult
from app.services.scoring import calculate_video_score


logger = logging.getLogger(__name__)


def _source_metric(metadata: dict, *names: str):
    """Read a metric from normalized fields or nested provider statistics."""
    if not isinstance(metadata, dict):
        return None
    candidates = [metadata]
    for key in ("statistics", "youtube_api_statistics", "metrics"):
        nested = metadata.get(key)
        if isinstance(nested, dict):
            candidates.append(nested)
    records = metadata.get("source_records")
    for source in records if isinstance(records, list) else []:
        nested_meta = source.get("source_metadata") if isinstance(source, dict) else None
        if isinstance(nested_meta, dict):
            candidates.append(nested_meta)
            for key in ("statistics", "youtube_api_statistics", "metrics"):
                nested = nested_meta.get(key)
                if isinstance(nested, dict):
                    candidates.append(nested)
    for candidate in candidates:
        for name in names:
            value = candidate.get(name)
            if value is not None and value != "":
                try:
                    return int(value)
                except (TypeError, ValueError):
                    continue
    return None


def _video_metrics(video, metadata: dict):
    """Prefer normalized model/provider values, then provider statistics."""
    return {
        "views": video.view_count if video.view_count is not None else _source_metric(metadata, "view_count", "viewCount"),
        "likes": video.like_count if video.like_count is not None else _source_metric(metadata, "like_count", "likeCount"),
        "comments": video.comment_count if video.comment_count is not None else _source_metric(metadata, "comment_count", "commentCount"),
    }

FEED_MIN_PER_TYPE = 5
FEED_MAX_PER_TYPE = 10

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

    # YouTube watch, Shorts, live and embed URLs.
    if host in {"youtube.com", "m.youtube.com", "music.youtube.com"}:
        return bool(parse_qs(parsed.query).get("v") or re.match(r"^/(shorts|live|embed)/[^/]+", path))
    if host == "youtu.be":
        return len(path.strip("/")) > 0

    # Instagram posts are accepted only when the URL or media metadata proves video content.
    if host in {"instagram.com", "m.instagram.com", "instagr.am"}:
        return bool(re.match(r"^/(reel|reels|tv)/[^/]+", path) or
                    (re.match(r"^/p/[^/]+", path) and (media_type in {"VIDEO", "REELS", "REEL"} or explicit_video or metadata.get("content_type") in {"video", "reel"} or metadata.get("is_reel") is True)))

    # Facebook video surfaces. Generic Page post permalinks require video attachment metadata.
    if host == "fb.watch":
        return True
    if host in {"facebook.com", "m.facebook.com", "web.facebook.com"}:
        # Hashtag/watch landing pages are discovery surfaces, not direct videos.
        if path.startswith("/watch/hashtag/") or path.rstrip("/") == "/watch/hashtag":
            return False
        return bool(re.match(r"^/(watch|reel|reels)/", path) or
                    re.search(r"/videos?/(?:[^/]+/)*\d+(?:/|$)", path) or
                    re.match(r"^/share/[vr]/[^/]+", path) or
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


def _clean_indexed_text(value):
    if not value:
        return None
    text = BeautifulSoup(unescape(str(value)), "html.parser").get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text).strip()
    if not text or re.search(r"\bseguidores\b.*\bsiguiendo\b.*\bpublicaciones\b", text, re.I):
        return None
    return text




def _content_bucket(item) -> str:
    """Classify a validated platform item as reel or standard video."""
    metadata = getattr(item, "source_metadata", None) or {}
    explicit = " ".join(str(metadata.get(key) or "") for key in (
        "content_type", "media_type", "media_product_type", "creative_type"
    )).lower().replace("-", "_")
    if metadata.get("is_reel") is True or metadata.get("is_short") is True:
        return "reels"
    if any(token in explicit for token in ("reel", "short", "instagram_reel", "facebook_reel")):
        return "reels"
    raw_url = str(getattr(item, "url", "") or "").lower()
    if re.search(r"instagram\.com/(reel|reels)/|facebook\.com/(reel|reels)/|youtube\.com/shorts/", raw_url):
        return "reels"
    tags = [str(tag).lower() for tag in (getattr(item, "tags", None) or [])]
    if any(tag in {"reel", "reels", "short", "shorts"} for tag in tags):
        return "reels"
    return "videos"

def _video_identity_key(raw_url: str, platform: str | None = None) -> str:
    """Canonical identity for cross-provider deduplication of the same video."""
    raw = str(raw_url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    path = parsed.path.rstrip("/")
    query = parse_qs(parsed.query)
    platform = str(platform or "").lower()

    # YouTube may appear as watch, Shorts, embed, youtu.be, or with tracking args.
    if host in {"youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}:
        video_id = (query.get("v") or [None])[0]
        if not video_id and host == "youtu.be":
            video_id = path.strip("/").split("/")[0]
        if not video_id:
            parts = [part for part in path.split("/") if part]
            if len(parts) >= 2 and parts[0] in {"shorts", "live", "embed", "v"}:
                video_id = parts[1]
        if video_id:
            return f"youtube:{video_id.lower()}"

    # Instagram shortcodes and TikTok/Vimeo IDs are stable across tracking params.
    if host in {"instagram.com", "m.instagram.com", "instagr.am"}:
        match = re.search(r"/(?:reel|reels|p|tv)/([^/]+)", path, re.I)
        if match:
            return f"instagram:{match.group(1).lower()}"
    if host.endswith("tiktok.com"):
        match = re.search(r"/video/(\d+)", path)
        if match:
            return f"tiktok:{match.group(1)}"
    if host.endswith("vimeo.com"):
        match = re.search(r"/(\d+)$", path)
        if match:
            return f"vimeo:{match.group(1)}"

    # Generic URL: ignore common tracking parameters but retain meaningful query.
    ignored = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "feature", "si"}
    clean_query = sorted((key, value) for key, values in query.items() if key.lower() not in ignored for value in values)
    query_string = "&".join(f"{key}={value}" for key, value in clean_query)
    return f"{host}{path.lower()}" + (f"?{query_string}" if query_string else "")


def _balance_video_payloads(videos: list[dict], limit: int):
    """Apply the same 5–10 per-type/platform policy to persisted and live feeds."""
    buckets = {}
    unique_videos = []
    seen_identities = set()
    for video in videos:
        identity = _video_identity_key(video.get("original_url"), video.get("source_platform"))
        if not identity or identity in seen_identities:
            continue
        seen_identities.add(identity)
        unique_videos.append(video)
    for video in unique_videos:
        platform = str(video.get("source_platform") or "unknown").lower()
        candidate = SimpleNamespace(
            url=video.get("original_url"),
            source_metadata=video.get("source_metadata") or {},
            tags=video.get("tags") or [],
        )
        kind = _content_bucket(candidate)
        buckets.setdefault(platform, {"reels": [], "videos": []})[kind].append(video)

    def rank(video):
        raw_date = video.get("published_at")
        try:
            date = datetime.fromisoformat(str(raw_date).replace("Z", "+00:00")) if raw_date else datetime.min
            if date.tzinfo is not None:
                date = date.astimezone(timezone.utc).replace(tzinfo=None)
        except (TypeError, ValueError):
            date = datetime.min
        return (date, int(video.get("verified_view_count") or -1))

    for platform in buckets:
        for kind in ("reels", "videos"):
            buckets[platform][kind].sort(key=rank, reverse=True)

    selected = []
    counts = {p: {"reels": 0, "videos": 0} for p in buckets}
    seen = set()

    def take(platform, kind, amount):
        added = 0
        for video in buckets[platform][kind]:
            key = str(video.get("original_url") or "").rstrip("/").lower()
            if not key or key in seen:
                continue
            if added >= amount or len(selected) >= limit:
                break
            seen.add(key); selected.append(video); added += 1
        return added

    for platform in sorted(buckets):
        for kind in ("reels", "videos"):
            counts[platform][kind] += take(platform, kind, 5)
    progress = True
    while len(selected) < limit and progress:
        progress = False
        for platform in sorted(buckets):
            for kind in ("reels", "videos"):
                if counts[platform][kind] >= FEED_MAX_PER_TYPE:
                    continue
                added = take(platform, kind, 1)
                counts[platform][kind] += added
                progress = progress or bool(added)
                if len(selected) >= limit:
                    break
            if len(selected) >= limit:
                break
    selected.sort(key=rank, reverse=True)
    # Always report the three required platforms, including zero-result platforms.
    for required_platform in ("youtube", "facebook", "instagram"):
        buckets.setdefault(required_platform, {"reels": [], "videos": []})
        counts.setdefault(required_platform, {"reels": 0, "videos": 0})
    balance = {}
    for platform, platform_buckets in buckets.items():
        for kind in ("reels", "videos"):
            # Keep count of unique available items, not number of providers.
            unique = {str(v.get("original_url") or "").rstrip("/").lower() for v in platform_buckets[kind]}
            platform_buckets[kind] = [v for v in platform_buckets[kind] if str(v.get("original_url") or "").rstrip("/").lower() in unique]
        balance[platform] = {
            "reels_available": len({str(v.get("original_url") or "").rstrip("/").lower() for v in platform_buckets["reels"]}),
            "reels_selected": counts[platform]["reels"],
            "reels_target_met": counts[platform]["reels"] >= FEED_MIN_PER_TYPE,
            "reels_supply_sufficient": len({str(v.get("original_url") or "").rstrip("/").lower() for v in platform_buckets["reels"]}) >= FEED_MIN_PER_TYPE,
            "videos_available": len({str(v.get("original_url") or "").rstrip("/").lower() for v in platform_buckets["videos"]}),
            "videos_selected": counts[platform]["videos"],
            "videos_target_met": counts[platform]["videos"] >= FEED_MIN_PER_TYPE,
            "videos_supply_sufficient": len({str(v.get("original_url") or "").rstrip("/").lower() for v in platform_buckets["videos"]}) >= FEED_MIN_PER_TYPE,
            "minimum_per_type": FEED_MIN_PER_TYPE, "maximum_per_type": FEED_MAX_PER_TYPE,
        }
    return selected, balance


def _latest_cutoff():
    try:
        days = max(1, min(int(os.getenv("VIRAL_VIDEO_MAX_AGE_DAYS", "30")), 365))
    except ValueError:
        days = 30
    return datetime.utcnow() - timedelta(days=days)


def _social_feed_rejection(item) -> Optional[str]:
    """Quality-gate SocialCrawl and authorized Meta social results.

    Missing thumbnails and upload timestamps are represented honestly rather than
    silently discarding otherwise valid public video permalinks. Never synthesize dates.
    """
    platform = str(getattr(item, "platform", None) or getattr(item, "source_platform", None) or "").lower()
    if platform not in {"facebook", "instagram"}:
        return None

    thumbnail = getattr(item, "thumbnail_url", None)
    metadata = getattr(item, "source_metadata", None) or {}
    # A missing thumbnail is a rendering limitation, not evidence that a direct
    # Reel/video permalink is invalid. Keep the item in the feed and let the card
    # render its existing preview fallback; otherwise an entire platform can be
    # starved simply because its search result omits an image URL.
    if not isinstance(thumbnail, str) or not thumbnail.startswith("https://"):
        metadata["thumbnail_status"] = "unavailable_from_source"
    else:
        metadata.setdefault("thumbnail_status", "available")
    published = _naive_utc(getattr(item, "published_at", None))
    if published is None:
        provider = str(metadata.get("provider") or "").lower()
        if provider != "socialcrawl":
            return "missing_upload_date"
        metadata["upload_date_status"] = "unavailable_from_socialcrawl_search_surface"
        return None

    if published < _latest_cutoff():
        return "outside_latest_window"
    if published > datetime.utcnow() + timedelta(days=1):
        return "invalid_future_upload_date"

    source = str(metadata.get("published_at_source") or "")
    if source in {"public_page_time_element", "open_graph_or_meta", "public_page_embedded_json", "public_page_embedded_timestamp"}:
        metadata["publication_date_verified"] = True

    # Engagement data is optional for feed inclusion. The UI must label each
    # unavailable counter honestly; lack of public counters must not remove a
    # legitimate recent Reel from discovery.
    return None


def _virality_assessment(views, likes, comments):
    """Classify popularity only from source-reported counters, never hashtags."""
    def threshold(name: str, default: int) -> int:
        try:
            return max(1, int(os.getenv(name, str(default))))
        except (TypeError, ValueError):
            return default

    view_threshold = threshold("VIRAL_MIN_VIEW_COUNT", 100_000)
    like_threshold = threshold("VIRAL_MIN_LIKE_COUNT", 10_000)
    comment_threshold = threshold("VIRAL_MIN_COMMENT_COUNT", 1_000)
    if views is not None and views >= view_threshold:
        return {
            "virality_status": "viral_by_views",
            "virality_evidence": f"{view_threshold:,}+ source-reported views",
        }
    if (likes is not None and likes >= like_threshold) or (comments is not None and comments >= comment_threshold):
        return {
            "virality_status": "high_engagement",
            "virality_evidence": f"{like_threshold:,}+ likes or {comment_threshold:,}+ comments",
        }
    if any(value is not None for value in (views, likes, comments)):
        return {"virality_status": "some_engagement", "virality_evidence": "Public engagement data available; viral threshold not met"}
    return {"virality_status": "insufficient_data", "virality_evidence": "No public engagement counters available"}

def _naive_utc(value):
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def video_to_api(video, db_id=None):
    metadata = video.source_metadata or {}
    metrics = _video_metrics(video, metadata)
    views = metrics["views"]
    likes = metrics["likes"]
    comments = metrics["comments"]
    # A transparent heuristic score; no synthetic engagement data is created.
    score_record = Video(title=video.title, original_url=video.url,
        verified_view_count=views, verified_like_count=likes,
        verified_comment_count=comments, published_at=_naive_utc(video.published_at),
        status="partially_verified", verification_confidence=0.75)
    viral_score = round(calculate_video_score(score_record, cross_source_signals=max(1, len(metadata.get("source_providers", [])))).total_score, 1)
    return {
        "id": db_id,
        "title": _clean_indexed_text(video.title) or "Untitled video",
        "description": _clean_indexed_text(video.description),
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
        "viral_score_basis": "heuristic trend signal, not proof of virality",
        **_virality_assessment(views, likes, comments),
    }


def persist_video(db: Session, item):
    url = item.url.strip()
    if not url:
        return None
    metadata = item.source_metadata or {}
    metrics = _video_metrics(item, metadata)
    row = db.query(Video).filter(Video.original_url == url).one_or_none()
    values = {
        "title": (_clean_indexed_text(item.title) or "Untitled video")[:500],
        "description": _clean_indexed_text(item.description),
        "thumbnail_url": item.thumbnail_url,
        "creator_name": item.creator_name,
        "source_platform": item.platform or (item.source_metadata or {}).get("provider"),
        "category": item.category,
        "tags": item.tags or [],
        "published_at": _naive_utc(item.published_at),
        "verified_view_count": metrics["views"],
        "verified_like_count": metrics["likes"],
        "verified_comment_count": metrics["comments"],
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
    views = row.verified_view_count if row.verified_view_count is not None else _source_metric(metadata, "view_count", "viewCount")
    likes = row.verified_like_count if row.verified_like_count is not None else _source_metric(metadata, "like_count", "likeCount")
    comments = row.verified_comment_count if row.verified_comment_count is not None else _source_metric(metadata, "comment_count", "commentCount")
    if row.published_at is None and str(metadata.get("search_freshness") or "").lower() in {"pw", "pm"}:
        metadata["upload_date_status"] = "unavailable_from_socialcrawl_search_surface"
    score_record = Video(
        title=row.title,
        original_url=row.original_url,
        verified_view_count=views,
        verified_like_count=likes,
        verified_comment_count=comments,
        published_at=row.published_at,
        status=row.status,
        verification_confidence=row.verification_confidence,
    )
    score = round(calculate_video_score(
        score_record, cross_source_signals=max(1, len(metadata["source_providers"]))
    ).total_score, 1)
    return {
        "id": row.id,
        "title": _clean_indexed_text(row.title) or "Untitled video",
        "description": _clean_indexed_text(row.description),
        "original_url": row.original_url,
        "thumbnail_url": row.thumbnail_url,
        "creator_name": row.creator_name,
        "source_platform": row.source_platform or "unknown",
        "category": row.category,
        "tags": row.tags or [],
        "published_at": row.published_at.isoformat() if row.published_at else None,
        "verified_view_count": views,
        "verified_like_count": likes,
        "verified_comment_count": comments,
        "viral_score": score,
        "ranking_position": None,
        "trending_rank": None,
        "verification_confidence": row.verification_confidence or 0.0,
        "status": row.status,
        "source_metadata": metadata,
        "viral_score_basis": "heuristic trend signal, not proof of virality",
        **_virality_assessment(views, likes, comments),
    }


def _is_renderable_database_video(row) -> bool:
    """Re-validate persisted URLs and exclude records created only by the retired indexed social providers."""
    metadata = {}
    source_rows = getattr(row, "sources", []) or []
    provider_names = set()
    current_social_evidence = False
    for source in source_rows:
        provider_name = str(getattr(source, "provider_name", "") or "").lower()
        if provider_name:
            provider_names.add(provider_name)
        source_metadata = source.source_metadata or {}
        if str(source_metadata.get("discovery_method") or "").lower().startswith("socialcrawl_"):
            current_social_evidence = True
        for key, value in source_metadata.items():
            metadata.setdefault(key, value)
        metadata_provider = str(source_metadata.get("provider") or "").lower()
        if metadata_provider:
            provider_names.add(metadata_provider)

    # Only current native providers may supply Facebook/Instagram rows to the
    # database-backed gallery. This also hides stale rows left by retired index sources.
    platform_name = str(getattr(row, "source_platform", "") or "").lower()
    if platform_name in {"facebook", "instagram"} and provider_names:
        current_sources = {"socialcrawl", "facebook", "instagram"}
        if not provider_names.intersection(current_sources) and not current_social_evidence:
            return False
    candidate = SimpleNamespace(
        url=getattr(row, "original_url", None),
        platform=getattr(row, "source_platform", None),
        source_metadata=metadata,
        thumbnail_url=getattr(row, "thumbnail_url", None),
        published_at=getattr(row, "published_at", None),
        view_count=getattr(row, "verified_view_count", None),
        like_count=getattr(row, "verified_like_count", None),
        comment_count=getattr(row, "verified_comment_count", None),
    )
    return _is_verified_video_candidate(candidate) and _social_feed_rejection(candidate) is None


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
        candidate_rows = (
            db.query(Video).filter(or_(
                Video.published_at >= _latest_cutoff(),
                and_(Video.published_at.is_(None),
                     Video.updated_at >= _latest_cutoff(),
                     Video.source_platform.in_(["facebook", "instagram"])),
            ))
            # Pull extra rows because stale invalid social landing pages may exist
            # in older database snapshots; validate before applying the display limit.
            .order_by(Video.published_at.desc(), Video.updated_at.desc(), Video.id.desc())
            .limit(max(limit * 5, limit))
            .all()
        )
        cached_rows = [row for row in candidate_rows if _is_renderable_database_video(row)]
        if cached_rows:
            cached_payloads, cached_balance = _balance_video_payloads(
                [_database_video_to_api(row) for row in cached_rows], limit
            )
            newest = max((row.updated_at for row in cached_rows if row.updated_at), default=None)
            return {
                "videos": cached_payloads,
                "count": len(cached_payloads),
                "feed_balance": cached_balance,
                "source_results": {"database": {"success": True, "count": len(cached_payloads)}},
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
    if not force_refresh and not prefer_database and cache and hasattr(cache, 'is_available') and cache.is_available:
        cached = await cache.get(cache_key)
        if cached:
            # Older Redis entries may predate the per-platform 5–10 quota.
            # Always re-apply current feed policy when reading a cached payload.
            cached_videos, cached_balance = _balance_video_payloads(
                list(cached.get("videos") or []), limit
            )
            cached["videos"] = cached_videos
            cached["count"] = len(cached_videos)
            cached["feed_balance"] = cached_balance
            cached["cache_status"] = "redis_balanced"
            logger.debug("Cache hit for %s; rebalanced %s videos", cache_key, len(cached_videos))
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
                    timeout=float(min(getattr(provider, "request_timeout_seconds", 9), 110)),
                )
            except asyncio.TimeoutError:
                timeout_seconds = float(min(getattr(provider, "request_timeout_seconds", 9), 110))
                message = f"Provider timed out after {timeout_seconds:g} seconds"
                logger.warning("Discovery provider %s timed out after %.1fs", provider.provider_name, timeout_seconds)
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

    # RSS/news/search sources often find valid YouTube URLs but do not expose
    # their engagement counters. Enrich these external-provider items in one
    # official YouTube Data API batch before deduplication/persistence.
    youtube_enricher = registry.get_provider("youtube")
    enrich_method = getattr(youtube_enricher, "enrich_external_youtube_videos", None)
    if callable(enrich_method):
        external_youtube_items = [
            item
            for _, provider_result in results
            if provider_result is not None
            for item in provider_result.videos
            if str(item.platform or "").lower() == "youtube"
            and str((item.source_metadata or {}).get("provider") or "").lower() != "youtube"
        ]
        if external_youtube_items:
            try:
                await asyncio.wait_for(enrich_method(external_youtube_items), timeout=20)
            except Exception as exc:
                logger.warning("Cross-provider YouTube metadata enrichment skipped: %s", exc)

    # Keep provider buckets until selection. A single high-volume provider must
    # not consume the entire global limit before later providers (Facebook and
    # Instagram indexed discovery are registered near the end) are considered.
    provider_items = {}
    source_results = {}
    for name, result in results:
        if result is None:
            source_results[name] = {"success": False, "count": 0, "error": "Provider execution failed"}
            continue
        accepted = []
        rejected = 0
        quality_rejections = {
            "missing_thumbnail": 0,
            "missing_upload_date": 0,
            "unverified_upload_date": 0,
            "outside_latest_window": 0,
            "invalid_future_upload_date": 0,
            "missing_engagement_metrics": 0,
        }
        old_or_undated = 0
        if result.success:
            for item in result.videos:
                published = _naive_utc(item.published_at)
                platform = str(item.platform or "").lower()
                metadata = dict(item.source_metadata or {})
                if published is None:
                    # SocialCrawl Facebook video search intentionally omits dates
                    # unless include=details is requested (which adds per-video cost).
                    # Keep valid direct videos with an explicit unknown-date label.
                    allow_undated_social = (
                        platform in {"facebook", "instagram"}
                        and str(metadata.get("provider") or "").lower() == "socialcrawl"
                    )
                    if not allow_undated_social:
                        old_or_undated += 1
                        if platform in {"facebook", "instagram"}:
                            quality_rejections["missing_upload_date"] += 1
                        continue
                    metadata["upload_date_status"] = "unavailable_from_socialcrawl_search_surface"
                    item.source_metadata = metadata
                elif published < _latest_cutoff():
                    old_or_undated += 1
                    if platform in {"facebook", "instagram"}:
                        quality_rejections["outside_latest_window"] += 1
                    continue
                if not _is_verified_video_candidate(item):
                    rejected += 1
                    continue
                rejection_reason = _social_feed_rejection(item)
                if rejection_reason:
                    quality_rejections[rejection_reason] = quality_rejections.get(rejection_reason, 0) + 1
                    continue
                item.source_metadata = dict(item.source_metadata or {})
                item.source_metadata.setdefault("provider", name)
                accepted.append(item)
        accepted.sort(key=lambda item: _naive_utc(item.published_at) or datetime.min, reverse=True)
        provider_items[name] = accepted
        source_results[name] = {
            "success": bool(result.success and accepted),
            "count": len(accepted),
            "raw_count": len(result.videos),
            "rejected_non_video_count": rejected,
            "rejected_old_or_undated_count": old_or_undated if result.success else 0,
            "accepted_without_thumbnail_count": sum(
                1 for item in accepted
                if not (isinstance(getattr(item, "thumbnail_url", None), str)
                        and item.thumbnail_url.startswith("https://"))
            ),
            "accepted_without_upload_date_count": sum(
                1 for item in accepted if getattr(item, "published_at", None) is None
            ),
            "quality_rejections": quality_rejections,
            "provider_diagnostics": getattr(result, "source_diagnostics", None),
            "error": result.error_message or (
                f"Filtered {sum(quality_rejections.values())} social result(s) with missing, stale, or unverifiable metadata."
                if result.success and not accepted and any(quality_rejections.values()) else
                (f"Rejected {rejected} non-video/article result(s)." if rejected and not accepted else None)
            ),
        }
    grouped = {}
    provider_urls = {}
    for provider_name, provider_videos in provider_items.items():
        provider_urls[provider_name] = []
        for item in provider_videos:
            if not item.url:
                continue
            key = _video_identity_key(item.url, item.platform)
            grouped.setdefault(key, []).append(item)
            provider_urls[provider_name].append(key)

    # Balanced platform/type quotas: target 5 Reels + 5 standard videos per
    # platform, never select more than 10 of either type per platform. Quotas
    # are best-effort because public indexes and platform APIs may return fewer
    # eligible items; expose the actual coverage in feed_balance below.
    candidates_by_platform = {}
    for key, matches in grouped.items():
        primary = matches[0]
        platform = str(getattr(primary, "platform", None) or "unknown").lower()
        bucket = _content_bucket(primary)
        candidates_by_platform.setdefault(platform, {"reels": [], "videos": []})[bucket].append(key)

    def candidate_rank(key):
        match = grouped[key][0]
        published = _naive_utc(getattr(match, "published_at", None))
        # Freshness first, then source-reported reach; missing metrics remain last.
        return (published or datetime.min, int(getattr(match, "view_count", None) or -1))

    for platform_buckets in candidates_by_platform.values():
        for bucket in ("reels", "videos"):
            platform_buckets[bucket].sort(key=candidate_rank, reverse=True)

    selected_urls = []
    selected_set = set()
    feed_balance = {}
    platform_names = sorted(candidates_by_platform)

    def take(platform, bucket, count):
        available = candidates_by_platform[platform][bucket]
        taken = 0
        for key in available:
            if key in selected_set:
                continue
            if taken >= count or len(selected_urls) >= limit:
                break
            selected_set.add(key)
            selected_urls.append(key)
            taken += 1
        return taken

    # First satisfy the minimum target for each active platform and content type.
    selected_counts = {platform: {"reels": 0, "videos": 0} for platform in platform_names}
    for platform in platform_names:
        for bucket in ("reels", "videos"):
            selected_counts[platform][bucket] += take(platform, bucket, FEED_MIN_PER_TYPE)

    # Then fill evenly, up to 10 per platform/type, prioritizing latest items.
    made_progress = True
    while len(selected_urls) < limit and made_progress:
        made_progress = False
        for platform in platform_names:
            for bucket in ("reels", "videos"):
                remaining = FEED_MAX_PER_TYPE - selected_counts[platform][bucket]
                if remaining <= 0 or len(selected_urls) >= limit:
                    continue
                before = len(selected_urls)
                added = take(platform, bucket, 1)
                if added:
                    selected_counts[platform][bucket] += added
                    made_progress = True
                if len(selected_urls) >= limit:
                    break
            if len(selected_urls) >= limit:
                break

    # Present selected results in newest-first order without losing the quota balance.
    selected_urls.sort(key=candidate_rank, reverse=True)
    for required_platform in ("youtube", "facebook", "instagram"):
        candidates_by_platform.setdefault(required_platform, {"reels": [], "videos": []})
        selected_counts.setdefault(required_platform, {"reels": 0, "videos": 0})
    platform_names = sorted(candidates_by_platform)
    for platform in platform_names:
        reels_available = len(candidates_by_platform[platform]["reels"])
        videos_available = len(candidates_by_platform[platform]["videos"])
        reels_selected = selected_counts[platform]["reels"]
        videos_selected = selected_counts[platform]["videos"]
        feed_balance[platform] = {
            "reels_available": reels_available, "reels_selected": reels_selected,
            "reels_target_met": reels_selected >= FEED_MIN_PER_TYPE,
            "reels_supply_sufficient": reels_available >= FEED_MIN_PER_TYPE,
            "videos_available": videos_available, "videos_selected": videos_selected,
            "videos_target_met": videos_selected >= FEED_MIN_PER_TYPE,
            "videos_supply_sufficient": videos_available >= FEED_MIN_PER_TYPE,
            "minimum_per_type": FEED_MIN_PER_TYPE, "maximum_per_type": FEED_MAX_PER_TYPE,
        }

    items = []
    for url in selected_urls:
        matches = grouped[url]
        # A URL may be discovered by RSS/search first and later by its official
        # platform API. Keep the primary card identity but merge stronger metadata
        # and source-reported counters from every provider before persistence.
        primary = matches[0]
        primary_metadata = dict(primary.source_metadata or {})

        def metric_rank(candidate, field):
            meta = candidate.source_metadata or {}
            source = str(meta.get(f"{field}_source") or meta.get("metrics_source") or meta.get("provider") or "").lower()
            if any(token in source for token in ("youtube_data_api", "facebook_graph_api", "instagram_graph_api")):
                return 100
            if any(token in source for token in ("public_page_embedded_json", "schema", "interactioncounter")):
                return 85
            if any(token in source for token in ("public_page", "open_graph", "meta")):
                return 75
            return 50

        for field in ("view_count", "like_count", "comment_count"):
            candidates = [candidate for candidate in matches if getattr(candidate, field, None) is not None]
            if candidates:
                candidates.sort(key=lambda candidate: (metric_rank(candidate, field), int(getattr(candidate, field))), reverse=True)
                chosen = candidates[0]
                setattr(primary, field, getattr(chosen, field))
                chosen_meta = chosen.source_metadata or {}
                field_source = chosen_meta.get(f"{field}_source") or chosen_meta.get("metrics_source") or chosen_meta.get("provider")
                if field_source:
                    primary_metadata[f"{field}_source"] = field_source

        # Preserve the best available media assets and publish date. Prefer an
        # actual platform date over a search-index page-age estimate.
        for field in ("thumbnail_url", "description", "creator_name"):
            if not getattr(primary, field, None):
                candidate = next((m for m in matches if getattr(m, field, None)), None)
                if candidate:
                    setattr(primary, field, getattr(candidate, field))
        date_candidates = [candidate for candidate in matches if candidate.published_at is not None]
        if date_candidates:
            def date_rank(candidate):
                source = str((candidate.source_metadata or {}).get("published_at_source") or "").lower()
                if source in {"youtube_data_api", "facebook_graph_api", "instagram_graph_api", "public_page_embedded_json", "open_graph_or_meta"}:
                    return 100
                if source in {"public_page_time_element", "public_page_embedded_timestamp"}:
                    return 90
                return 50
            date_candidates.sort(key=lambda candidate: (date_rank(candidate), _naive_utc(candidate.published_at)), reverse=True)
            dated = date_candidates[0]
            primary.published_at = dated.published_at
            date_meta = dated.source_metadata or {}
            for key in ("published_at_source", "published_at_precision", "publication_date_verified"):
                if key in date_meta:
                    primary_metadata[key] = date_meta[key]

        source_records = []
        for match in matches:
            metadata = dict(match.source_metadata or {})
            source_records.append({"provider_name": metadata.get("provider") or match.platform or "unknown",
                                   "source_metadata": metadata})
        primary.source_metadata = primary_metadata
        primary.source_metadata["source_records"] = source_records
        primary.source_metadata["source_providers"] = list(dict.fromkeys(x["provider_name"] for x in source_records))
        # Preserve reactions as their own metric when Facebook exposes aggregate
        # reactions but not an explicit like counter.
        if primary_metadata.get("reaction_count") is None:
            reaction_source = next((m for m in matches if isinstance((m.source_metadata or {}).get("reaction_count"), (int, float))), None)
            if reaction_source:
                primary.source_metadata["reaction_count"] = reaction_source.source_metadata["reaction_count"]
        items.append(primary)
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
            saved_by_provider = {}
            for item in items:
                metadata = item.source_metadata or {}
                source_records = metadata.get("source_records") or []
                provider_names_for_item = {
                    source.get("provider_name") for source in source_records if source.get("provider_name")
                } or {metadata.get("provider") or item.platform or "unknown"}
                for provider_name in provider_names_for_item:
                    saved_by_provider[provider_name] = saved_by_provider.get(provider_name, 0) + 1
            for provider_name, saved_count in saved_by_provider.items():
                if provider_name in source_results:
                    source_results[provider_name]["persisted_count"] = saved_count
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
        candidate_rows = (
            db.query(Video).filter(or_(
                Video.published_at >= _latest_cutoff(),
                and_(Video.published_at.is_(None),
                     Video.updated_at >= _latest_cutoff(),
                     Video.source_platform.in_(["facebook", "instagram"])),
            ))
            .order_by(Video.published_at.desc(), Video.updated_at.desc(), Video.id.desc())
            .limit(max(limit * 5, limit))
            .all()
        )
        persisted_rows = [row for row in candidate_rows if _is_renderable_database_video(row)][:limit]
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

    output, feed_balance = _balance_video_payloads(output, limit)
    result = {"videos": output, "count": len(output), "source_results": source_results,
            "feed_balance": feed_balance,
            "query": query, "generated_at": datetime.utcnow().isoformat(),
            "cache_status": cache_status, "persistence": persistence}

    # Cache the result
    if cache and hasattr(cache, 'is_available') and cache.is_available:
        try:
            await cache.set(cache_key, result, ttl=settings.TRENDING_CACHE_TTL_SECONDS)
        except Exception as e:
            logger.debug(f"Cache set failed: {e}")

    return result
