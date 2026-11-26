"""Background tasks for video verification."""

import logging
from celery import shared_task
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.verification.verify_pending_videos",
    max_retries=3,
    default_retry_delay=30,
)
def verify_pending_videos(self, limit: int = 20):
    """
    Verify pending videos.

    This task:
    1. Finds videos with PENDING status
    2. Validates each video URL and metadata
    3. Updates verification status
    4. Triggers scoring for verified videos
    """
    from app.db.base import get_db
    from app.models.video_models import Video, VideoVerification, VideoStatus

    db = next(get_db())

    try:
        # Get pending videos
        pending_videos = db.query(Video).filter(
            Video.status == VideoStatus.PENDING
        ).limit(limit).all()

        logger.info(f"Verifying {len(pending_videos)} pending videos")

        verified_count = 0
        rejected_count = 0
        partial_count = 0

        for video in pending_videos:
            try:
                result = _verify_single_video(video)
                if result == "verified":
                    verified_count += 1
                elif result == "partially_verified":
                    partial_count += 1
                else:
                    rejected_count += 1
            except Exception as e:
                logger.error(f"Verification failed for video {video.id}: {e}")
                rejected_count += 1

        db.commit()

        logger.info(f"Verification complete: {verified_count} verified, {partial_count} partial, {rejected_count} rejected")

        # Trigger scoring update if we have verified videos
        if verified_count > 0:
            from app.workers.tasks.scoring import update_all_viral_scores
            update_all_viral_scores.delay()

        return {
            "verified": verified_count,
            "partially_verified": partial_count,
            "rejected": rejected_count,
        }

    except Exception as e:
        logger.error(f"Batch verification failed: {e}")
        db.rollback()
        raise self.retry(exc=e)

    finally:
        db.close()


def _verify_single_video(video) -> str:
    """Verify a single video. Returns verification status."""
    from app.db.base import get_db
    from app.models.video_models import Video, VideoVerification, VideoStatus
    import httpx

    db = next(get_db())

    try:
        # Create verification record
        verification = VideoVerification(
            video_id=video.id,
            status=VideoStatus.PENDING,
            confidence=0.0,
        )
        db.add(verification)

        issues = []
        checks = {
            "url_resolves": False,
            "has_video_content": False,
            "thumbnail_valid": False,
            "metadata_consistent": False,
        }

        # 1. Check if URL resolves
        try:
            response = httpx.head(video.original_url, follow_redirects=True, timeout=10)
            if response.status_code == 200:
                checks["url_resolves"] = True
            else:
                issues.append(f"URL returned status {response.status_code}")
        except Exception as e:
            issues.append(f"URL check failed: {str(e)}")

        # 2. Check thumbnail
        if video.thumbnail_url:
            try:
                response = httpx.head(video.thumbnail_url, timeout=5)
                if response.status_code == 200:
                    checks["thumbnail_valid"] = True
                else:
                    issues.append(f"Thumbnail returned status {response.status_code}")
            except Exception as e:
                issues.append(f"Thumbnail check failed: {str(e)}")

        # 3. Basic metadata consistency
        if video.title and video.original_url:
            checks["metadata_consistent"] = True
        else:
            issues.append("Missing title or URL")

        # 4. Video content check (simplified - in production would use browser automation)
        checks["has_video_content"] = checks["url_resolves"]

        # Determine status
        passed_checks = sum(1 for v in checks.values() if v)

        if passed_checks >= 3:
            status = VideoStatus.VERIFIED
            confidence = 0.9
        elif passed_checks >= 2:
            status = VideoStatus.PARTIALLY_VERIFIED
            confidence = 0.6
        else:
            status = VideoStatus.REJECTED
            confidence = 0.0

        # Update video
        video.status = status
        video.verification_confidence = confidence
        video.last_verified_at = datetime.utcnow()

        # Update verification record
        verification.status = status
        verification.confidence = confidence
        verification.url_resolves = checks["url_resolves"]
        verification.has_video_content = checks["has_video_content"]
        verification.thumbnail_valid = checks["thumbnail_valid"]
        verification.metadata_consistent = checks["metadata_consistent"]
        verification.issues = issues
        verification.verification_method = "automated_http_check"

        db.commit()

        return status.value

    except Exception as e:
        logger.error(f"Error verifying video {video.id}: {e}")
        video.status = VideoStatus.REJECTED
        db.commit()
        return VideoStatus.REJECTED.value

    finally:
        db.close()


@celery_app.task(
    bind=True,
    name="app.workers.tasks.verification.reverify_video",
)
def reverify_video(self, video_id: int):
    """Re-verify a specific video."""
    from app.db.base import get_db
    from app.models.video_models import Video, VideoStatus

    db = next(get_db())

    try:
        video = db.query(Video).filter(Video.id == video_id).first()
        if not video:
            return {"error": "Video not found"}

        video.status = VideoStatus.PENDING
        db.commit()

        result = _verify_single_video(video)
        return {"video_id": video_id, "status": result}

    except Exception as e:
        logger.error(f"Re-verification failed for {video_id}: {e}")
        raise self.retry(exc=e)
    finally:
        db.close()