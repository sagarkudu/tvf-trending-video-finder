"""Background tasks for video discovery."""

import logging
from datetime import datetime
from celery import shared_task
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.discovery.run_discovery_pipeline",
    max_retries=3,
    default_retry_delay=60,
)
def run_discovery_pipeline(self, category: str = None, limit: int = 50):
    """
    Run the full video discovery pipeline.

    This task:
    1. Discovers videos from all active providers
    2. Normalizes and deduplicates results
    3. Stores new videos for verification
    4. Triggers verification tasks

    Args:
        category: Optional category filter
        limit: Maximum videos per provider
    """
    from app.db.base import get_db
    from app.discovery.providers.registry import get_registry
    from app.models.video_models import Video, VideoSource, DiscoveryJob
    from app.core.config import settings
    from app.discovery.providers import register_all_providers

    db_generator = get_db()
    db = next(db_generator)
    registry = get_registry()
    job = None

    try:
        # Celery workers are separate processes; they must register their own providers.
        if not registry.get_all_providers():
            register_all_providers(registry, config=settings.PROVIDER_CONFIG)
        # Create job record
        job = DiscoveryJob(
            job_type="discovery",
            status=DiscoveryJob.Status.RUNNING,
            provider_names=list(registry.get_all_providers().keys()),
        )
        job.started_at = datetime.utcnow()
        db.add(job)
        db.commit()

        logger.info(f"Starting discovery pipeline (job_id={job.id})")

        # Import async functions
        import asyncio

        async def run_discovery():
            # Discover from all providers
            results = await registry.discover_from_all(query=category, limit=limit)

            all_videos = []
            videos_by_url = {}
            for provider_name, result in results.items():
                if result.success:
                    for video in result.videos:
                        video.source_metadata = dict(video.source_metadata or {})
                        video.source_metadata["provider"] = provider_name
                        all_videos.append(video)
                        videos_by_url.setdefault(video.url.rstrip("/"), []).append((provider_name, video))

            # Deduplicate display records while retaining every source sighting.
            unique_videos = registry.deduplicate_videos({p: [v for v in all_videos if v.source_metadata.get("provider") == p] for p in results.keys()})

            logger.info(f"Discovered {len(unique_videos)} unique videos")

            # Store new videos
            new_videos = []
            for video_info in unique_videos:
                # Check if already exists
                existing = db.query(Video).filter(
                    Video.original_url == video_info.url
                ).first()

                if not existing:
                    video = Video(
                        title=video_info.title,
                        description=video_info.description,
                        original_url=video_info.url,
                        thumbnail_url=video_info.thumbnail_url,
                        creator_name=video_info.creator_name,
                        source_platform=video_info.platform,
                        category=video_info.category,
                        tags=video_info.tags,
                        status="pending",
                        published_at=video_info.published_at,
                    )
                    db.add(video)
                    db.flush()  # Get ID

                    new_videos.append(video)
                else:
                    video = existing
                    video.updated_at = datetime.utcnow()
                    # Refresh only source-provided values; never invent missing metrics.
                    if video_info.view_count is not None:
                        video.verified_view_count = video_info.view_count
                    if video_info.like_count is not None:
                        video.verified_like_count = video_info.like_count
                    if video_info.comment_count is not None:
                        video.verified_comment_count = video_info.comment_count
                    # Backfill classifications and media metadata on existing rows
                    # discovered before SocialCrawl category normalization existed.
                    if video_info.category:
                        video.category = video_info.category
                    if video_info.tags:
                        video.tags = video_info.tags
                    if video_info.thumbnail_url and not video.thumbnail_url:
                        video.thumbnail_url = video_info.thumbnail_url
                    if video_info.creator_name and not video.creator_name:
                        video.creator_name = video_info.creator_name

                for source_index, (provider_name, source_video) in enumerate(videos_by_url.get(video_info.url.rstrip("/"), [])):
                    exists = db.query(VideoSource).filter(
                        VideoSource.video_id == video.id,
                        VideoSource.provider_name == provider_name,
                        VideoSource.source_url == video_info.url,
                    ).first()
                    if not exists:
                        db.add(VideoSource(video_id=video.id, provider_name=provider_name,
                            source_url=video_info.url, source_metadata=source_video.source_metadata,
                            is_primary=(source_index == 0)))

            db.commit()

            # Update job
            job.status = DiscoveryJob.Status.COMPLETED
            job.completed_at = datetime.utcnow()
            job.result_summary = {
                "total_discovered": len(all_videos),
                "unique_videos": len(unique_videos),
                "new_videos": len(new_videos),
                "provider_results": {k: v.success for k, v in results.items()},
            }
            db.commit()

            # Trigger verification for new videos
            if new_videos:
                from app.workers.tasks.verification import verify_pending_videos
                verify_pending_videos.delay(limit=len(new_videos))

            return job.result_summary

        # Run async discovery
        result = asyncio.run(run_discovery())
        logger.info(f"Discovery pipeline completed: {result}")
        return result

    except Exception as e:
        logger.error(f"Discovery pipeline failed: {e}")
        db.rollback()
        if job:
            job.status = DiscoveryJob.Status.FAILED
            job.completed_at = datetime.utcnow()
            job.error_message = str(e)
            db.commit()
        raise self.retry(exc=e)

    finally:
        db.close()
        try:
            next(db_generator)
        except StopIteration:
            pass


@celery_app.task(
    bind=True,
    name="app.workers.tasks.discovery.search_by_keywords",
    max_retries=2,
)
def search_by_keywords(self, keywords: list, limit: int = 20):
    """
    Search for videos by keywords across all providers.

    Args:
        keywords: List of search keywords
        limit: Maximum videos per keyword
    """
    from app.discovery.providers.registry import get_registry

    registry = get_registry()

    import asyncio

    async def run_search():
        all_results = []
        for keyword in keywords[:10]:  # Limit keywords
            results = await registry.discover_from_all(query=keyword, limit=limit)
            for provider_name, result in results.items():
                if result.success:
                    all_results.extend(result.videos)

        # Deduplicate
        seen = set()
        unique = []
        for video in all_results:
            if video.url not in seen:
                seen.add(video.url)
                unique.append(video)

        return {
            "keywords": keywords,
            "total_found": len(all_results),
            "unique_videos": len(unique),
        }

    return asyncio.run(run_search())

@celery_app.task(name="app.workers.tasks.discovery.expire_stale_videos")
def expire_stale_videos(max_age_days: int = None):
    """Prune the historical video archive only after its retention window."""
    from datetime import timedelta
    from app.db.base import get_db
    from app.models.video_models import Video
    import os
    age = max_age_days if max_age_days is not None else int(os.getenv("TRENDING_MAX_AGE_DAYS", "365"))
    age = max(1, min(age, 365))
    db_generator = get_db()
    db = next(db_generator)
    try:
        cutoff = datetime.utcnow() - timedelta(days=age)
        # created_at is the first-seen timestamp. updated_at changes whenever a
        # provider rediscovers a video and must not extend archive retention.
        deleted = db.query(Video).filter(Video.created_at < cutoff).delete(synchronize_session=False)
        db.commit()
        try:
            import asyncio
            from app.services.cache import get_cache_service
            cache = get_cache_service()
            async def clear_feed_cache():
                await cache.clear_pattern("trending")
                await cache.clear_pattern("category")
            asyncio.run(clear_feed_cache())
        except Exception as cache_error:
            logger.warning("Could not invalidate feed cache after expiry: %s", cache_error)
        logger.info("Pruned %s archived videos first discovered more than %s days ago", deleted, age)
        return {"deleted": deleted, "retention_days": age, "cutoff": cutoff.isoformat()}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
