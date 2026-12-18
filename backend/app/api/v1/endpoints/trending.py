"""Trending feed endpoints for the first-party UI and external consumers."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
import json
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db.base import get_db
from app.models.video_models import Video, TrendingRanking
from app.services.discovery_service import discover_live, _video_identity_key, _source_metric

router = APIRouter()

@router.get("/trending")
async def get_trending_videos(
    limit: int = Query(60, ge=1, le=100),
    refresh: bool = Query(False, description="Force a fresh provider fetch and persist results"),
    db: Session = Depends(get_db),
):
    """Return persisted results by default; refresh providers only when requested."""
    return await discover_live(None, limit, db, force_refresh=refresh, prefer_database=True)


def _resolve_archive_dates(period: str, start_date: Optional[date], end_date: Optional[date], today: Optional[date] = None):
    """Resolve inclusive calendar dates for a historical trending query."""
    today = today or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    if period == "custom":
        if not start_date or not end_date:
            from fastapi import HTTPException
            raise HTTPException(status_code=422, detail="start_date and end_date are required when period=custom")
        start, end = start_date, end_date
    else:
        days_by_period = {"7d": 7, "14d": 14, "30d": 30, "365d": 365}
        days = days_by_period.get(period)
        if days is None:
            from fastapi import HTTPException
            raise HTTPException(status_code=422, detail="period must be one of 7d, 14d, 30d, 365d, custom")
        end = today
        start = today - timedelta(days=days - 1)
    if start > end:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")
    if (end - start).days > 364:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="Historical archive queries are limited to 365 days")
    return start, end


@router.get("/trending/archive")
def get_trending_archive(
    period: str = Query("7d", description="7d, 14d, 30d, 365d, or custom"),
    start_date: Optional[date] = Query(None, description="Inclusive YYYY-MM-DD; required for custom period"),
    end_date: Optional[date] = Query(None, description="Inclusive YYYY-MM-DD; required for custom period"),
    platform: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Return unique videos that appeared in persisted daily trending rankings."""
    start, end = _resolve_archive_dates(period, start_date, end_date)
    ist = ZoneInfo("Asia/Kolkata")
    # UI/API date boundaries are calendar dates in India; convert local
    # midnight boundaries to naive UTC to match the database timestamps.
    start_dt = datetime.combine(start, time.min, tzinfo=ist).astimezone(timezone.utc).replace(tzinfo=None)
    end_exclusive = datetime.combine(end + timedelta(days=1), time.min, tzinfo=ist).astimezone(timezone.utc).replace(tzinfo=None)

    query = (db.query(TrendingRanking, Video)
             .join(Video, Video.id == TrendingRanking.video_id)
             .filter(TrendingRanking.rank_date >= start_dt,
                     TrendingRanking.rank_date < end_exclusive))
    if platform:
        query = query.filter(Video.source_platform.ilike(platform.strip()))
    if category:
        query = query.filter(Video.category.ilike(category.strip()))

    rows = query.order_by(TrendingRanking.rank_date.desc(), TrendingRanking.position.asc()).all()
    grouped = {}
    for ranking, video in rows:
        grouped.setdefault(video.id, {"video": video, "history": []})["history"].append(ranking)

    items = []
    for group in grouped.values():
        video = group["video"]
        history = sorted(group["history"], key=lambda r: r.rank_date)
        latest = history[-1]
        best = min(history, key=lambda r: r.position)
        source_metadata = {}
        for source in video.sources or []:
            for key, value in (source.source_metadata or {}).items():
                source_metadata.setdefault(key, value)
        views = video.verified_view_count if video.verified_view_count is not None else _source_metric(source_metadata, "view_count", "viewCount")
        likes = video.verified_like_count if video.verified_like_count is not None else _source_metric(source_metadata, "like_count", "likeCount")
        comments = video.verified_comment_count if video.verified_comment_count is not None else _source_metric(source_metadata, "comment_count", "commentCount")
        items.append({
            "id": video.id,
            "title": video.title,
            "description": video.description,
            "original_url": video.original_url,
            "thumbnail_url": video.thumbnail_url,
            "creator_name": video.creator_name,
            "source_platform": video.source_platform,
            "category": video.category,
            "tags": video.tags or [],
            "published_at": video.published_at.isoformat() if video.published_at else None,
            "created_at": video.created_at.isoformat() if video.created_at else None,
            "updated_at": video.updated_at.isoformat() if video.updated_at else None,
            "verified_view_count": views,
            "verified_like_count": likes,
            "verified_comment_count": comments,
            "source_metadata": source_metadata,
            "viral_score": latest.score,
            "ranking_position": latest.position,
            "trending_rank": latest.position,
            "verification_confidence": video.verification_confidence,
            "status": video.status,
            "first_trending_at": history[0].rank_date.isoformat(),
            "last_trending_at": latest.rank_date.isoformat(),
            "appearances": len(history),
            "best_rank": best.position,
            "latest_rank": latest.position,
            "trend_history": [{"date": r.rank_date.isoformat(), "rank": r.position, "score": r.score,
                               "reason": r.ranking_reason} for r in history],
        })

    items.sort(key=lambda item: (item["last_trending_at"], item["appearances"], -item["best_rank"]), reverse=True)
    items = items[:limit]
    return {
        "items": items,
        "count": len(items),
        "filters": {"period": period, "start_date": start.isoformat(), "end_date": end.isoformat(),
                    "platform": platform, "category": category, "limit": limit},
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }


@router.get("/public/trending")
def get_public_trending(
    limit: int = Query(60, ge=1, le=500),
    platform: Optional[str] = Query(None, description="Optional platform filter"),
    category: Optional[str] = Query(None),
    min_per_platform: int = Query(5, ge=0, le=100),
    max_per_platform: int = Query(10, ge=1, le=100),
    freshness_days: int = Query(7, ge=1, le=365),
    platform_limits: Optional[str] = Query(None, description='JSON map, e.g. {"youtube":{"min":5,"max":10}}'),
    db: Session = Depends(get_db),
):
    """Stable public contract for other frontends; serves persisted data only."""
    cutoff = datetime.utcnow() - timedelta(days=freshness_days)
    query = db.query(Video).filter(Video.updated_at >= cutoff, Video.original_url.isnot(None))
    if platform:
        query = query.filter(Video.source_platform.ilike(platform.strip()))
    if category:
        query = query.filter(Video.category.ilike(category.strip()))
    rows = query.order_by(Video.updated_at.desc(), Video.verified_view_count.desc()).all()
    grouped = {}
    for row in rows:
        key = (row.source_platform or "unknown").lower()
        grouped.setdefault(key, []).append(row)
    try:
        limits_by_platform = json.loads(platform_limits) if platform_limits else {}
        if not isinstance(limits_by_platform, dict):
            limits_by_platform = {}
    except (TypeError, ValueError):
        limits_by_platform = {}
    selected = []
    platform_stats = {}
    seen_identities = set()
    for name, items in sorted(grouped.items()):
        rule = limits_by_platform.get(name, {})
        rule = rule if isinstance(rule, dict) else {}
        try:
            platform_min = max(0, min(100, int(rule.get("min", min_per_platform))))
        except (TypeError, ValueError):
            platform_min = min_per_platform
        try:
            platform_max = max(1, min(100, int(rule.get("max", max_per_platform))))
        except (TypeError, ValueError):
            platform_max = max_per_platform
        chosen = []
        for item in items:
            identity = _video_identity_key(item.original_url, item.source_platform)
            if not identity or identity in seen_identities:
                continue
            seen_identities.add(identity)
            chosen.append(item)
            if len(chosen) >= platform_max:
                break
        selected.extend(chosen)
        platform_stats[name] = {"available": len(items), "returned": len(chosen),
                                "minimum_target": platform_min, "maximum": platform_max,
                                "minimum_met": len(items) >= platform_min}
    # Per-platform caps are applied before the overall response cap.
    selected = selected[:limit]
    returned_counts = {}
    for row in selected:
        name = (row.source_platform or "unknown").lower()
        returned_counts[name] = returned_counts.get(name, 0) + 1
    for name, stats in platform_stats.items():
        stats["returned"] = returned_counts.get(name, 0)
    items = []
    for row in selected:
        source_metadata = {}
        for source in row.sources or []:
            for key, value in (source.source_metadata or {}).items():
                source_metadata.setdefault(key, value)
        items.append({
            "id": row.id,
            "title": row.title,
            "platform_name": (row.source_platform or "unknown").lower(),
            "thumbnail_url": row.thumbnail_url,
            "original_url": row.original_url,
            "views": row.verified_view_count if row.verified_view_count is not None else _source_metric(source_metadata, "view_count", "viewCount"),
            "comments_number": row.verified_comment_count if row.verified_comment_count is not None else _source_metric(source_metadata, "comment_count", "commentCount"),
            "published_at": row.published_at.isoformat() if row.published_at else None,
            "category": row.category,
            "tags": row.tags or [],
            "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        })
    return {
        "items": items,
        "count": len(selected),
        "filters": {"platform": platform, "category": category, "freshness_days": freshness_days},
        "platforms": platform_stats,
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }
