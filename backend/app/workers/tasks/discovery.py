"""Background tasks for video discovery."""

import logging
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
    from app.models.video_models import Video, VideoSource, DiscoveryJob, DiscoveryJobStatus

    db = next(get_db())
    registry = get_registry()

    try:
        # Create job record
        job = DiscoveryJob(
            job_type="discovery",
            status=DiscoveryJobStatus.RUNNING,
            provider_names=list(registry.get_all_providers().keys()),
        )
        db.add(job)
        db.commit()

        logger.info(f"Starting discovery pipeline (job_id={job.id})")

        # Import async functions
        import asyncio

        async def run_discovery():
            # Discover from all providers
            results = await registry.discover_from_all(query=category, limit=limit)

            all_videos = []
            for provider_name, result in results.items():
                if result.success:
                    for video in result.videos:
                        video.source_metadata = video.source_metadata or {}
                        video.source_metadata["provider"] = provider_name
                    all_videos.extend(result.videos)

            # Deduplicate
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

                    # Add source
                    source = VideoSource(
                        video_id=video.id,
                        provider_name=video_info.source_metadata.get("provider", "unknown"),
                        source_url=video_info.url,
                        source_metadata=video_info.source_metadata,
                        is_primary=True,
                    )
                    db.add(source)

                    new_videos.append(video)

            db.commit()

            # Update job
            job.status = DiscoveryJobStatus.COMPLETED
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
            job.status = DiscoveryJobStatus.FAILED
            job.error_message = str(e)
            db.commit()
        raise self.retry(exc=e)

    finally:
        db.close()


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