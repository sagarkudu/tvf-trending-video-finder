"""Video endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.models.video_models import Video, VideoMetrics, VideoVerification

router = APIRouter()


@router.get("/videos/{video_id}")
async def get_video(video_id: int, db: Session = Depends(get_db)):
    """Get detailed information about a specific video."""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    return {
        "id": video.id,
        "title": video.title,
        "description": video.description,
        "original_url": video.original_url,
        "thumbnail_url": video.thumbnail_url,
        "creator_name": video.creator_name,
        "source_platform": video.source_platform,
        "category": video.category,
        "tags": video.tags,
        "summary": video.summary,
        "published_at": video.published_at,
        "status": video.status,
        "verification_confidence": video.verification_confidence,
        "verified_view_count": video.verified_view_count,
        "verified_like_count": video.verified_like_count,
        "verified_comment_count": video.verified_comment_count,
    }


@router.get("/videos/{video_id}/metrics")
async def get_video_metrics(video_id: int, db: Session = Depends(get_db)):
    """Get historical engagement metrics for a video."""
    metrics = (
        db.query(VideoMetrics)
        .filter(VideoMetrics.video_id == video_id)
        .order_by(VideoMetrics.captured_at.desc())
        .all()
    )
    return metrics


@router.get("/videos/{video_id}/verification")
async def get_video_verification(video_id: int, db: Session = Depends(get_db)):
    """Get the latest verification result for a video."""
    verification = (
        db.query(VideoVerification)
        .filter(VideoVerification.video_id == video_id)
        .order_by(VideoVerification.verified_at.desc())
        .first()
    )
    if not verification:
        raise HTTPException(status_code=404, detail="Verification not found")

    return {
        "id": verification.id,
        "video_id": verification.video_id,
        "status": verification.status,
        "confidence": verification.confidence,
        "verified_at": verification.verified_at,
        "url_resolves": verification.url_resolves,
        "has_video_content": verification.has_video_content,
        "thumbnail_valid": verification.thumbnail_valid,
        "metadata_consistent": verification.metadata_consistent,
        "issues": verification.issues,
    }