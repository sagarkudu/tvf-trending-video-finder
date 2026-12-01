"""Background tasks for AI-generated insights."""

import logging
from datetime import datetime
from typing import List, Dict, Any
from celery import shared_task
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.insights.generate_daily_insights",
    max_retries=2,
)
def generate_daily_insights(self):
    """
    Generate AI-powered daily insights about trending videos.

    This task:
    1. Analyzes the top 10 trending videos
    2. Identifies emerging topics and patterns
    3. Generates insights about viral trends
    4. Stores insights for the frontend
    """
    from app.db.base import get_db
    from app.models.video_models import Video, TrendingRanking, ViralScore, AIInsight, VideoStatus

    db_generator = get_db()
    db = next(db_generator)

    try:
        # Get today's top 10
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        rankings = db.query(TrendingRanking).filter(
            TrendingRanking.rank_date >= today
        ).order_by(TrendingRanking.position).limit(10).all()

        if not rankings:
            logger.warning("No rankings available for insights")
            return {}

        video_ids = [r.video_id for r in rankings]
        videos = db.query(Video).filter(Video.id.in_(video_ids)).all()

        # Build insights
        insights = {
            "generated_at": datetime.utcnow().isoformat(),
            "top_videos": [],
            "trending_topics": [],
            "category_breakdown": {},
            "key_insights": [],
        }

        # Generate video insights
        for ranking in rankings:
            video = next((v for v in videos if v.id == ranking.video_id), None)
            if video:
                video_data = {
                    "position": ranking.position,
                    "title": video.title,
                    "url": video.original_url,
                    "description": video.description[:200] if video.description else None,
                    "score": ranking.score,
                    "reason": ranking.ranking_reason,
                    "category": video.category,
                    "source": video.source_platform,
                }
                insights["top_videos"].append(video_data)

        # Analyze categories
        category_counts = {}
        for video in videos:
            cat = video.category or "other"
            category_counts[cat] = category_counts.get(cat, 0) + 1

        # Sort by count
        sorted_categories = sorted(category_counts.items(), key=lambda x: x[1], reverse=True)
        insights["category_breakdown"] = dict(sorted_categories[:5])

        # Generate topic insights
        insights["trending_topics"] = _extract_trending_topics(videos)

        # Generate evidence-based insights using the shared AI Intelligence Agent.
        insights["key_insights"] = _generate_key_insights(videos, rankings)
        insight_confidence = 0.5
        try:
            import asyncio
            from app.agents.insights_agent import AIIntelligenceAgent
            agent_result = asyncio.run(AIIntelligenceAgent().execute(videos=videos))
            if agent_result.success and agent_result.data:
                insights["key_insights"] = agent_result.data.get("insights", insights["key_insights"])
                insights["insight_generation_method"] = agent_result.data.get("generation_method", "rule_based")
                insight_confidence = agent_result.confidence
        except Exception as agent_error:
            logger.warning("AI Intelligence Agent unavailable; retained rule-based insights: %s", agent_error)

        # Store insights
        insight_record = AIInsight(
            insight_type="daily_trending",
            title=f"Daily Viral Video Trends - {datetime.utcnow().strftime('%Y-%m-%d')}",
            content=str(insights),
            confidence=insight_confidence,
            related_videos=video_ids,
        )
        db.add(insight_record)
        db.commit()

        # Store in cache
        from app.services.cache import get_cache_service
        cache = get_cache_service()
        import asyncio
        asyncio.run(cache.set_ai_insights(insights))

        logger.info(f"Generated daily insights: {len(insights['top_videos'])} videos analyzed")

        return insights

    except Exception as e:
        logger.error(f"Insights generation failed: {e}")
        if 'db' in locals():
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
    name="app.workers.tasks.insights.generate_category_insights",
)
def generate_category_insights(self, category: str):
    """Generate insights for a specific category."""
    from app.db.base import get_db
    from app.models.video_models import Video, AIInsight

    db_generator = get_db()
    db = next(db_generator)

    try:
        # Get top videos in category
        videos = db.query(Video).filter(
            Video.category == category,
            Video.status == "verified"
        ).order_by(Video.created_at.desc()).limit(10).all()

        if not videos:
            return {"message": f"No videos for category {category}"}

        # Generate category summary
        summary = {
            "category": category,
            "video_count": len(videos),
            "top_video": videos[0].title if videos else None,
            "insights": _generate_category_insights_content(videos),
        }

        # Store insight
        insight = AIInsight(
            insight_type="category_trending",
            title=f"Trending in {category.title()}",
            content=str(summary),
            confidence=0.55,
        )
        db.add(insight)
        db.commit()

        return summary

    except Exception as e:
        logger.error(f"Category insights failed: {e}")
        raise
    finally:
        db.close()
        try:
            next(db_generator)
        except StopIteration:
            pass


def _extract_trending_topics(videos) -> List[str]:
    """Extract trending topics from video titles and tags."""
    topics = []

    # Analyze tags
    all_tags = []
    for video in videos:
        if video.tags:
            if isinstance(video.tags, list):
                all_tags.extend(video.tags)
            elif isinstance(video.tags, str):
                all_tags.extend(video.tags.split(','))

    # Count tag frequency
    tag_counts = {}
    for tag in all_tags:
        tag_clean = tag.lower().strip() if isinstance(tag, str) else str(tag).lower()
        tag_counts[tag_clean] = tag_counts.get(tag_clean, 0) + 1

    # Top tags
    sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)
    topics = [{"tag": tag, "count": count} for tag, count in sorted_tags[:10]]

    return topics


def _generate_key_insights(videos, rankings) -> List[str]:
    """Generate key insights about the trending videos."""
    insights = []

    # Time-based insight
    if videos:
        now = datetime.utcnow()
        recent_videos = [v for v in videos if v.published_at and (now - v.published_at.replace(tzinfo=None)).days <= 7]
        if len(recent_videos) >= len(videos) * 0.7:
            insights.append("Most trending videos are less than a week old")

    # Growth pattern
    for ranking in rankings[:3]:
        if ranking.score and ranking.score > 80:
            insights.append(f"Videos at positions 1-3 show exceptional viral growth")

    # Source diversity
    sources = set(v.source_platform for v in videos if v.source_platform)
    if len(sources) > 1:
        insights.append(f"Trends span multiple platforms: {', '.join(sorted(sources))}")

    return insights[:5]  # Limit to top 5


def _generate_category_insights_content(videos) -> List[str]:
    """Generate content insights for a category."""
    content = []

    if not videos:
        return content

    # Most popular creator
    creators = {}
    for v in videos:
        if v.creator_name:
            creators[v.creator_name] = creators.get(v.creator_name, 0) + 1

    if creators:
        top_creator = max(creators.items(), key=lambda x: x[1])
        content.append(f"Top creator: {top_creator[0]} with {top_creator[1]} trending videos")

    # Most common tag
    all_tags = []
    for v in videos:
        if v.tags:
            all_tags.extend(v.tags if isinstance(v.tags, list) else [])

    if all_tags:
        tag_counts = {}
        for tag in all_tags:
            tag_str = tag.lower().strip() if isinstance(tag, str) else str(tag)
            tag_counts[tag_str] = tag_counts.get(tag_str, 0) + 1
        top_tag = max(tag_counts.items(), key=lambda x: x[1])
        content.append(f"Most popular tag: {top_tag[0]}")

    return content