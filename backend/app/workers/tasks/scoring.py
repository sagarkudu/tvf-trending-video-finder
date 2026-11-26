"""Background tasks for viral scoring and ranking."""

import logging
from datetime import datetime
from celery import shared_task
from app.workers.celery_app import celery_app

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

    db = next(get_db())
    scorer = ViralScorer()

    try:
        # Get all verified videos
        videos = db.query(Video).filter(
            Video.status == VideoStatus.VERIFIED
        ).limit(limit).all()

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
                source_count = video.sources.count() if hasattr(video, 'sources') else 1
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
        ranked_video_ids = rank_videos_by_score(videos, scores, limit=10)

        # Clear old rankings for today
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        db.query(TrendingRanking).filter(
            TrendingRanking.rank_date >= today
        ).delete()

        # Create new rankings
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


@celery_app.task(
    bind=True,
    name="app.workers.tasks.scoring.collect_metrics",
)
def collect_metrics(self, video_ids: list = None):
    """
    Collect engagement metrics for videos.

    Args:
        video_ids: Optional list of video IDs to update. If None, update all verified.
    """
    from app.db.base import get_db
    from app.models.video_models import Video, VideoMetrics, VideoStatus

    db = next(get_db())

    try:
        query = db.query(Video).filter(Video.status == VideoStatus.VERIFIED)
        if video_ids:
            query = query.filter(Video.id.in_(video_ids))

        videos = query.limit(50).all()

        for video in videos:
            # In production, fetch actual metrics from providers
            # For now, create placeholder metrics
            metrics = VideoMetrics(
                video_id=video.id,
                view_count=video.verified_view_count,
                like_count=video.verified_like_count,
                comment_count=video.verified_comment_count,
                captured_at=datetime.utcnow(),
            )
            db.add(metrics)

        db.commit()
        return {"metrics_collected": len(videos)}

    except Exception as e:
        logger.error(f"Metrics collection failed: {e}")
        db.rollback()
        raise
    finally:
        db.close()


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