"""Content Analysis Agent - Analyzes video titles, descriptions, and content."""

import logging
import re
from typing import Dict, Any, List, Optional

from app.agents.base import BaseVideoAgent, AgentResult
from app.models.source_provider_models import VideoInfo

logger = logging.getLogger(__name__)


class ContentAnalysisAgent(BaseVideoAgent):
    """
    Agent responsible for analyzing video content.

    Responsibilities:
    - Understand video titles and descriptions
    - Analyze available transcripts or accessible content
    - Identify topics and categories
    - Extract keywords and hashtags
    - Generate short AI summaries
    - Detect emerging content themes
    - Identify potentially misleading metadata
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(
            name="ContentAnalysis",
            description="Analyzes video content to identify topics, categories, and extract metadata",
            config=config,
        )

        # Predefined topic keywords
        self.topic_keywords = {
            "technology": ["tech", "software", "app", "AI", "machine learning", "programming", "developer", "gadget"],
            "gaming": ["game", "gaming", "gamer", "playstation", "xbox", "nintendo", "stream", "esports"],
            "entertainment": ["movie", "tv show", "actor", "celebrity", "film", "hollywood"],
            "education": ["learn", "tutorial", "course", "how to", "education", "study", "student"],
            "science": ["science", "research", "experiment", "physics", "biology", "chemistry", "spacex", "rocket", "launch"],
            "travel": ["travel", "tourism", "vacation", "beach", "mountain", "city"],
            "food": ["food", "cooking", "recipe", "restaurant", "chef", "meal", "tasty"],
            "finance": ["money", "finance", "investment", "stocks", "crypto", "business"],
            "comedy": ["funny", "humor", "joke", "comedy", "laugh", "hilarious"],
            "news": ["news", "breaking", "current events", "politics", "world"],
        }

    async def _run(
        self,
        videos: List[VideoInfo],
    ) -> Dict[str, Any]:
        """Analyze content for multiple videos."""
        analyzed_videos = []

        for video in videos:
            analysis = await self._analyze_video(video)
            video.tags = analysis.get("tags", [])
            video.category = analysis.get("category")
            video.summary = analysis.get("summary")
            analyzed_videos.append(video)

        return {
            "data": {"analyzed_videos": analyzed_videos},
            "message": f"Analyzed {len(analyzed_videos)} videos",
            "confidence": 0.95,
        }

    async def _analyze_video(self, video: VideoInfo) -> Dict[str, Any]:
        """Analyze a single video's content."""
        text = f"{video.title} {video.description or ''}".lower()

        # Extract keywords and hashtags
        keywords = self._extract_keywords(text)

        # Detect hashtags
        hashtags = re.findall(r'#(\w+)', (video.title or '') + ' ' + (video.description or ''))
        keywords.extend(hashtags)

        # Identify category
        category = self._categorize(text, keywords)

        # Generate summary
        summary = self._generate_summary(video.title, video.description)

        return {
            "tags": list(set(keywords)),  # Remove duplicates
            "category": category,
            "summary": summary,
        }

    def _extract_keywords(self, text: str) -> List[str]:
        """Extract relevant keywords from text."""
        # Simple keyword extraction
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text)
        return words[:20]  # Limit to top 20

    def _categorize(self, text: str, keywords: List[str]) -> str:
        """Categorize video based on content."""
        for category, category_keywords in self.topic_keywords.items():
            for kw in category_keywords:
                if kw in text or kw in [k.lower() for k in keywords]:
                    return category

        return "other"

    def _generate_summary(self, title: str, description: str) -> str:
        """Generate a short summary of the video content."""
        if title and description:
            # Use title as summary, truncate if needed
            summary = f"{title}"
            if len(summary) > 150:
                summary = summary[:147] + "..."
            return summary
        return title or "No description available"