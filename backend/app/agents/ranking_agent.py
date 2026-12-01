"""Viral Ranking Agent - Calculates scores and ranks trending videos."""

import logging
from typing import Dict, Any, List, Optional

from app.agents.base import BaseVideoAgent, AgentResult
from app.models.video_models import Video
from app.services.scoring import calculate_video_score

logger = logging.getLogger(__name__)


class ViralRankingAgent(BaseVideoAgent):
    """
    Agent responsible for calculating viral scores and ranking videos.

    Responsibilities:
    - Calculate normalized trending scores
    - Combine engagement, growth, recency, and relevance
    - Eliminate duplicate results
    - Rank verified videos
    - Select the Top 10 most relevant trending videos
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(
            name="ViralRanking",
            description="Calculates viral scores and ranks videos",
            config=config,
        )

        # Configuration
        self.max_rankings = config.get("max_rankings", 10)
        self.score_threshold = config.get("score_threshold", 50.0)

    async def _run(
        self,
        videos: List[Video],
    ) -> Dict[str, Any]:
        """Rank videos by viral score."""
        scores = {}
        ranked_videos = []

        for video in videos:
            score = calculate_video_score(video)
            scores[video.id] = score

            if score.total_score >= self.score_threshold:
                ranked_videos.append({
                    "video": video,
                    "score": score.total_score,
                    "factors": {
                        "view_growth": score.view_growth_score,
                        "engagement_rate": score.engagement_rate_score,
                        "recency": score.recency_score,
                    },
                })

        # Sort by score descending
        ranked_videos.sort(key=lambda x: x["score"], reverse=True)

        # Take top N
        top_videos = ranked_videos[:self.max_rankings]

        return {
            "data": {
                "ranked_videos": top_videos,
                "total_analyzed": len(videos),
                "videos_meeting_threshold": len(ranked_videos),
            },
            "message": f"Ranked {len(top_videos)} videos from {len(videos)}",
            "confidence": min(1.0, len(top_videos) / max(self.max_rankings, 1)),
        }