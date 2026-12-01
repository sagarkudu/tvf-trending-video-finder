"""AI Intelligence Agent - Generates insights about trending videos."""

import logging
import json
import os
import httpx
from typing import Dict, Any, List, Optional
from datetime import datetime

from app.agents.base import BaseVideoAgent, AgentResult
from app.models.video_models import Video, AIInsight
from app.core.config import settings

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
        config = config or {}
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

        generation_method = "rule_based"
        llm_insights = await self._generate_llm_insights(videos)
        if llm_insights:
            insights = llm_insights
            generation_method = "openai"
        return {
            "data": {
                "insights": insights[:self.max_insights],
                "generated_at": datetime.utcnow().isoformat(),
                "generation_method": generation_method,
            },
            "message": f"Generated {min(len(insights), self.max_insights)} insights using {generation_method}",
            "confidence": 0.75 if generation_method == "openai" else 0.55,
        }

    async def _generate_llm_insights(self, videos: List[Video]) -> List[str]:
        """Generate grounded insights from source-returned fields when an API key exists."""
        api_key = settings.OPENAI_API_KEY
        if not api_key or not videos:
            return []
        model = os.getenv("OPENAI_INSIGHTS_MODEL", "gpt-4o-mini")
        evidence = [{
            "title": video.title,
            "description": (video.description or "")[:500],
            "platform": video.source_platform,
            "category": video.category,
            "views": video.verified_view_count,
            "likes": video.verified_like_count,
            "comments": video.verified_comment_count,
            "published_at": video.published_at.isoformat() if video.published_at else None,
        } for video in videos[:30]]
        prompt = (
            "Analyze only the supplied video metadata. Return a JSON object with an `insights` array "
            "of 1-5 concise, evidence-based observations. Do not infer view growth, causality, or "
            "cross-platform reach without historical/cross-source evidence. Explicitly say when data is missing. "
            "Do not invent statistics, creators, dates, or platform facts. Evidence: " + json.dumps(evidence, ensure_ascii=False)
        )
        try:
            async with httpx.AsyncClient(timeout=35) as client:
                response = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={"model": model, "temperature": 0.2,
                          "response_format": {"type": "json_object"},
                          "messages": [{"role": "system", "content": "You are a cautious data analyst. Never fabricate evidence."},
                                       {"role": "user", "content": prompt}]},
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                values = parsed.get("insights", [])
                return [str(value)[:700] for value in values if isinstance(value, str) and value.strip()][:self.max_insights]
        except Exception as exc:
            logger.warning("OpenAI insight generation failed; using evidence-based rules: %s", exc)
            return []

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
            topics.append(f"#{tag} appears in {count} of the discovered videos")

        return topics

    def _generate_trend_explanations(self, videos: List[Video]) -> List[str]:
        """Generate explanations for why videos are trending."""
        explanations = []

        for video in videos[:3]:  # Top 3 videos
            observations = []
            if video.verified_view_count is not None:
                observations.append(f"source-reported views: {video.verified_view_count:,}")
            if video.category:
                observations.append(f"category: {video.category.replace('_', ' ')}")
            if video.published_at:
                days_old = max(0, (datetime.utcnow() - video.published_at).days)
                observations.append(f"published {days_old} day(s) ago")

            if observations:
                explanations.append(f"'{video.title[:50]}...' — " + "; ".join(observations))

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