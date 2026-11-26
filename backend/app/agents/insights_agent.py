"""AI Intelligence Agent - Generates insights about trending videos."""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from app.agents.base import BaseVideoAgent, AgentResult
from app.models.video_models import Video, AIInsight

logger = logging.getLogger(__name__)


class AIIntelligenceAgent(BaseVideoAgent):
    """
    Agent responsible for generating AI-powered insights.

    Responsibilities:
    - Analyze the final Top 10
    - Identify emerging viral topics
    - Generate daily trend reports
    - Identify popular content categories
    - Explain why each video is trending
    - Generate concise AI-powered insights
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(
            name="AIIntelligence",
            description="Generates AI-powered insights about trending videos and topics",
            config=config,
        )

        # Configuration
        self.max_insights = config.get("max_insights", 5)

    async def _run(
        self,
        videos: List[Video],
    ) -> Dict[str, Any]:
        """Generate insights for trending videos."""
        insights = []

        # Topic analysis
        topic_insights = self._analyze_topics(videos)
        insights.extend(topic_insights)

        # Trend explanations
        trend_explanations = self._generate_trend_explanations(videos)
        insights.extend(trend_explanations)

        # Category insights
        category_insights = self._analyze_categories(videos)
        insights.extend(category_insights)

        return {
            "data": {
                "insights": insights[:self.max_insights],
                "generated_at": datetime.utcnow().isoformat(),
            },
            "message": f"Generated {min(len(insights), self.max_insights)} insights",
            "confidence": 0.9,
        }

    def _analyze_topics(self, videos: List[Video]) -> List[str]:
        """Analyze trending topics."""
        topics = []

        # Collect all tags
        all_tags = []
        for video in videos:
            if video.tags:
                all_tags.extend(video.tags if isinstance(video.tags, list) else [])

        # Count tag frequency
        tag_counts = {}
        for tag in all_tags:
            tag_str = tag.lower().strip() if isinstance(tag, str) else str(tag)
            tag_counts[tag_str] = tag_counts.get(tag_str, 0) + 1

        # Top topics
        sorted_topics = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:3]
        for tag, count in sorted_topics:
            topics.append(f"#{tag} is trending with {count} videos")

        return topics

    def _generate_trend_explanations(self, videos: List[Video]) -> List[str]:
        """Generate explanations for why videos are trending."""
        explanations = []

        for video in videos[:3]:  # Top 3 videos
            reasons = []
            if video.verified_view_count and video.verified_view_count > 10000:
                reasons.append("massive view counts")
            if video.category:
                reasons.append(f"{video.category.replace('_', ' ')} buzz")
            if video.published_at:
                days_old = (datetime.utcnow() - video.published_at).days
                if days_old <= 3:
                    reasons.append("fresh release")
                elif days_old <= 7:
                    reasons.append("recent viral growth")

            if reasons:
                explanations.append(f"'{video.title[:50]}...' trending because of: {', '.join(reasons)}")

        return explanations

    def _analyze_categories(self, videos: List[Video]) -> List[str]:
        """Analyze video categories."""
        categories = []
        category_counts = {}

        for video in videos:
            cat = video.category or "other"
            category_counts[cat] = category_counts.get(cat, 0) + 1

        sorted_categories = sorted(category_counts.items(), key=lambda x: x[1], reverse=True)[:3]
        for cat, count in sorted_categories:
            categories.append(f"{cat.replace('_', ' ').title()}: {count} video{'s' if count > 1 else ''}")

        return categories