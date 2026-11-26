"""Trending videos endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List

from app.db.base import get_db
from app.models.video_models import TrendingRanking, Video, VideoStatus

router = APIRouter()


@router.get("/trending", summary="Get top 10 trending videos")
async def get_trending_videos(db: Session = Depends(get_db)):
    """Get top 10 trending videos for today."""
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    rankings = (
        db.query(TrendingRanking)
        .join(Video)
        .filter(TrendingRanking.rank_date >= today)
        .filter(Video.status == VideoStatus.VERIFIED)
        .order_by(TrendingRanking.position)
        .limit(10)
        .all()
    )

    results = []
    for r in rankings:
        video = db.query(Video).filter(Video.id == r.video_id).first()
        if video:
            results.append({
                "id": r.id,
                "video_id": r.video_id,
                "position": r.position,
                "rank_date": r.rank_date,
                "ranking_reason": r.ranking_reason,
                "score": r.score,
                "video": {
                    "id": video.id,
                    "title": video.title,
                    "description": video.description,
                    "original_url": video.original_url,
                    "thumbnail_url": video.thumbnail_url,
                    "creator_name": video.creator_name,
                    "source_platform": video.source_platform,
                    "category": video.category,
                    "verified_view_count": video.verified_view_count,
                    "viral_score": r.score,
                    "status": video.status,
                }
            })

    return results