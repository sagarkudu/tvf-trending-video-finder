"""Background tasks for video verification."""

import logging
import re
from datetime import datetime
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

    db_generator = get_db()
    db = next(db_generator)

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

        # Both fully and partially verified videos are eligible for ranking.
        # Trigger scoring for either outcome so successful discovery can produce
        # a historical snapshot even when providers cannot supply every check.
        if verified_count > 0 or partial_count > 0:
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
        try:
            next(db_generator)
        except StopIteration:
            pass


def _verify_single_video(video) -> str:
    """Verify a single video. Returns verification status."""
    from app.db.base import get_db
    from app.models.video_models import Video, VideoVerification, VideoStatus
    import httpx

    db_generator = get_db()
    db = next(db_generator)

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

        # 3. Metadata must be backed by a recorded provider source.
        if video.title and video.original_url and getattr(video, "sources", None):
            checks["metadata_consistent"] = True
        else:
            issues.append("Missing title or URL")

        # 4. Confirm provider-specific video evidence; a webpage response alone is insufficient.
        if checks["url_resolves"]:
            from urllib.parse import urlparse, parse_qs
            parsed = urlparse(video.original_url)
            host, path = parsed.netloc.lower(), parsed.path.lower()
            youtube_url = (host.endswith("youtube.com") and path == "/watch" and bool(parse_qs(parsed.query).get("v"))) or host.endswith("youtu.be")
            instagram_url = host.endswith("instagram.com") and ("/reel/" in path or "/p/" in path)
            facebook_url = (host.endswith("facebook.com") and ("/watch" in path or "/videos/" in path or "/reel/" in path)) or host.endswith("fb.watch")
            tiktok_url = host.endswith("tiktok.com") and "/video/" in path
            reddit_url = host.endswith("reddit.com") and "/comments/" in path
            x_url = host in {"x.com", "twitter.com"} and "/status/" in path
            dailymotion_url = host.endswith("dailymotion.com") and "/video/" in path or host == "dai.ly"
            vimeo_url = host.endswith("vimeo.com") and bool(re.search(r"/\d+", path))
            pinterest_url = host.endswith("pinterest.com") and "/pin/" in path
            linkedin_url = host.endswith("linkedin.com") and ("/posts/" in path or "/feed/update/" in path)
            for source in getattr(video, "sources", []) or []:
                meta = source.source_metadata or {}
                provider = (source.provider_name or "").lower()
                if ((provider == "youtube" and meta.get("video_id"))
                    or (provider == "instagram" and meta.get("media_type") in {"VIDEO", "REELS"})
                    or (provider == "facebook" and "video" in str(meta.get("attachment_type", "")).lower())
                    or (provider == "reddit" and meta.get("is_native_reddit_video"))):
                    checks["has_video_content"] = True
                    break
            if (video.source_platform == "youtube" and youtube_url) or (video.source_platform == "instagram" and instagram_url) or (video.source_platform == "facebook" and facebook_url) or (video.source_platform == "tiktok" and tiktok_url) or (video.source_platform == "reddit" and reddit_url) or (video.source_platform in {"x", "twitter"} and x_url) or (video.source_platform == "dailymotion" and dailymotion_url) or (video.source_platform == "vimeo" and vimeo_url) or (video.source_platform == "pinterest" and pinterest_url) or (video.source_platform == "linkedin" and linkedin_url) or path.endswith((".mp4", ".m3u8", ".webm", ".mov")):
                checks["has_video_content"] = True

        # Determine status
        passed_checks = sum(1 for v in checks.values() if v)

        if checks["has_video_content"] and checks["url_resolves"] and checks["metadata_consistent"] and passed_checks >= 3:
            status = VideoStatus.VERIFIED
            confidence = 0.9
        elif checks["url_resolves"] and checks["metadata_consistent"] and passed_checks >= 2:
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
        try:
            next(db_generator)
        except StopIteration:
            pass


@celery_app.task(
    bind=True,
    name="app.workers.tasks.verification.reverify_video",
)
def reverify_video(self, video_id: int):
    """Re-verify a specific video."""
    from app.db.base import get_db
    from app.models.video_models import Video, VideoStatus

    db_generator = get_db()
    db = next(db_generator)

    try:
        video = db.query(Video).filter(Video.id == video_id).first()
        if not video:
            return {"error": "Video not found"}

        video.status = VideoStatus.PENDING
        db.commit()

        result = _verify_single_video(video)
        db.commit()
        return {"video_id": video_id, "status": result}

    except Exception as e:
        logger.error(f"Re-verification failed for {video_id}: {e}")
        raise self.retry(exc=e)
    finally:
        db.close()
        try:
            next(db_generator)
        except StopIteration:
            pass