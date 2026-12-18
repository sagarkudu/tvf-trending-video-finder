"""Background tasks for viral scoring and ranking."""

import logging
from datetime import datetime
from celery import shared_task
from app.workers.celery_app import celery_app
from app.models.video_models import Video

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.scoring.update_all_viral_scores",
    max_retries=2,
)
def update_all_viral_scores(self, limit: int = 100):
    """
    Update viral scores for all verified videos.

    This task:
    1. Gets all verified videos
    2. Calculates viral scores for each
    3. Stores scores in database
    4. Updates trending rankings
    """
    from app.db.base import get_db
    from app.models.video_models import Video, VideoMetrics, ViralScore, TrendingRanking, VideoStatus
    from app.services.scoring import ViralScorer, calculate_video_score, rank_videos_by_score

    db_generator = get_db()
    db = next(db_generator)
    scorer = ViralScorer()

    try:
        # Get all verified videos
        # Partially verified records are still useful trend candidates when their
        # source URL and metadata have been checked. Excluding them meant that
        # platforms whose providers cannot satisfy every verification signal
        # never entered the historical ranking archive.
        videos = db.query(Video).filter(
            Video.status.in_([VideoStatus.VERIFIED, VideoStatus.PARTIALLY_VERIFIED])
        ).order_by(Video.updated_at.desc(), Video.created_at.desc()).limit(limit).all()

        logger.info(f"Updating viral scores for {len(videos)} verified videos")

        scores = {}
        cross_source_cache = {}

        for video in videos:
            try:
                # Get current metrics
                current_metrics = db.query(VideoMetrics).filter(
                    VideoMetrics.video_id == video.id
                ).order_by(VideoMetrics.captured_at.desc()).first()

                # Get historical metrics
                historical_metrics = db.query(VideoMetrics).filter(
                    VideoMetrics.video_id == video.id
                ).order_by(VideoMetrics.captured_at.asc()).all()

                # Get cross-source signal count
                source_count = len(video.sources) if hasattr(video, 'sources') else 1
                cross_source_cache[video.id] = source_count

                # Calculate topic momentum (simplified)
                topic_score = _calculate_topic_momentum(video.category)

                # Calculate score
                factors = calculate_video_score(
                    video,
                    current_metrics,
                    historical_metrics,
                    cross_source_signals=source_count,
                    topic_trend_score=topic_score,
                )

                scores[video.id] = factors

                # Store viral score
                viral_score = ViralScore(
                    video_id=video.id,
                    calculated_at=datetime.utcnow(),
                    view_growth_score=factors.view_growth_score,
                    engagement_rate_score=factors.engagement_rate_score,
                    engagement_growth_score=factors.engagement_growth_score,
                    recency_score=factors.recency_score,
                    cross_source_score=factors.cross_source_score,
                    topic_momentum_score=factors.topic_momentum_score,
                    total_score=factors.total_score,
                    confidence=factors.confidence,
                    score_breakdown={
                        "view_growth": factors.view_growth_score,
                        "engagement_rate": factors.engagement_rate_score,
                        "engagement_growth": factors.engagement_growth_score,
                        "recency": factors.recency_score,
                        "cross_source": factors.cross_source_score,
                        "topic_momentum": factors.topic_momentum_score,
                    },
                )
                db.add(viral_score)

            except Exception as e:
                logger.error(f"Scoring failed for video {video.id}: {e}")

        # Rank videos and update trending
        ranked_video_ids = rank_videos_by_score(videos, scores, limit=50)

        # Clear old rankings for today
        from datetime import timezone
        from zoneinfo import ZoneInfo
        today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).replace(hour=0, minute=0, second=0, microsecond=0)
        today = today_ist.astimezone(timezone.utc).replace(tzinfo=None)
        # Never erase a valid snapshot when a scoring cycle has no eligible
        # candidates (for example, while verification is still running).
        if ranked_video_ids:
            db.query(TrendingRanking).filter(
                TrendingRanking.rank_date >= today
            ).delete(synchronize_session=False)

        # Create the latest snapshot for today. The archive retains previous
        # calendar days; only today's provisional ranking is replaced.
        for position, video_id in enumerate(ranked_video_ids, 1):
            video = next(v for v in videos if v.id == video_id)
            score_data = scores.get(video_id)

            ranking = TrendingRanking(
                video_id=video_id,
                position=position,
                rank_date=datetime.utcnow(),
                ranking_reason=_generate_ranking_reason(video, score_data),
                score=score_data.total_score if score_data else 0.0,
            )
            db.add(ranking)

        db.commit()

        logger.info(f"Updated rankings: Top {len(ranked_video_ids)} videos ranked")

        # Trigger insights generation
        from app.workers.tasks.insights import generate_daily_insights
        generate_daily_insights.delay()

        return {
            "videos_scored": len(scores),
            "top_10": ranked_video_ids,
        }

    except Exception as e:
        logger.error(f"Score update failed: {e}")
        db.rollback()
        raise self.retry(exc=e)

    finally:
        db.close()
        try:
            next(db_generator)
        except StopIteration:
            pass


@celery_app.task(
    bind=True,
    name="app.workers.tasks.scoring.collect_metrics",
    max_retries=2,
)
def collect_metrics(self, video_ids: list = None):
    """Fetch fresh metrics from official providers; never snapshot stale values as new."""
    from app.db.base import get_db
    from app.models.video_models import Video, VideoMetrics, VideoStatus
    from app.discovery.providers.registry import get_registry
    from app.discovery.providers import register_all_providers
    from app.core.config import settings
    import asyncio

    db_generator = get_db()
    db = next(db_generator)
    registry = get_registry()
    try:
        if not registry.get_all_providers():
            register_all_providers(registry, config=settings.PROVIDER_CONFIG)
        query = db.query(Video).filter(Video.status.in_([VideoStatus.VERIFIED, VideoStatus.PARTIALLY_VERIFIED]))
        if video_ids:
            query = query.filter(Video.id.in_(video_ids))
        videos = query.limit(50).all()

        async def fetch_one(video):
            provider = registry.get_provider((video.source_platform or "").lower())
            if provider is None:
                return video.id, None
            try:
                metrics = await provider.fetch_engagement_metrics(video.original_url)
                return video.id, metrics
            except Exception as exc:
                logger.warning("Metric refresh failed for video %s: %s", video.id, exc)
                return video.id, None

        async def fetch_all():
            return await asyncio.gather(*(fetch_one(video) for video in videos))
        metrics_by_id = dict(asyncio.run(fetch_all()))
        collected = 0
        for video in videos:
            metrics = metrics_by_id.get(video.id)
            if not metrics:
                continue
            view_count = metrics.get("view_count")
            like_count = metrics.get("like_count")
            comment_count = metrics.get("comment_count")
            # Update only fields explicitly returned by the source API.
            if view_count is not None:
                video.verified_view_count = int(view_count)
            if like_count is not None:
                video.verified_like_count = int(like_count)
            if comment_count is not None:
                video.verified_comment_count = int(comment_count)
            db.add(VideoMetrics(video_id=video.id, view_count=view_count, like_count=like_count,
                                comment_count=comment_count, share_count=metrics.get("share_count"),
                                captured_at=datetime.utcnow(), source_url=video.original_url))
            collected += 1
        db.commit()
        return {"videos_checked": len(videos), "fresh_metric_snapshots": collected}
    except Exception as exc:
        db.rollback()
        logger.exception("Metric collection failed")
        raise self.retry(exc=exc)
    finally:
        db.close()
        try:
            next(db_generator)
        except StopIteration:
            pass


def _calculate_topic_momentum(category: str) -> float:
    """Calculate topic momentum score for a category."""
    # In production, analyze trending topics from multiple sources
    # For now, return a baseline score
    if not category:
        return 50.0

    # Some categories trend higher
    trending_categories = {
        "technology": 70,
        "artificial_intelligence": 85,
        "gaming": 75,
        "entertainment": 65,
        "science": 60,
    }

    return trending_categories.get(category.lower(), 50.0)


def _generate_ranking_reason(video: Video, score_data) -> str:
    """Generate human-readable ranking explanation."""
    if not score_data:
        return f"Ranked based on overall viral potential"

    factors = []
    if score_data.view_growth_score > 70:
        factors.append("rapid view growth")
    if score_data.engagement_rate_score > 70:
        factors.append("high engagement")
    if score_data.recency_score > 70:
        factors.append("very recent content")
    if score_data.cross_source_score > 70:
        factors.append("cross-platform popularity")

    if factors:
        return f"Trending due to: {', '.join(factors)}"
    else:
        return f"Solid overall viral metrics"