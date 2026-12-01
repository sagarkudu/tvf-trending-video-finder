"""Viral Trend Detection Agent - Identifies trending videos with rapid growth."""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from app.agents.base import BaseVideoAgent, AgentResult
from app.models.video_models import Video, VideoMetrics

logger = logging.getLogger(__name__)


class ViralTrendDetectionAgent(BaseVideoAgent):
    """
    Agent responsible for identifying videos with viral growth patterns.

    Responsibilities:
    - Identify videos with rapidly increasing popularity
    - Analyze historical engagement changes
    - Detect engagement acceleration
    - Compare recent and historical performance
    - Identify emerging viral topics
    - Distinguish established popularity from new viral growth
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(
            name="ViralTrendDetection",
            description="Detects viral growth patterns and trending momentum in videos",
            config=config,
        )

        # Configuration
        self.min_views_for_growth = config.get("min_views_for_growth", 100)
        self.growth_threshold_percent = config.get("growth_threshold_percent", 20)
        self.analysis_window_days = config.get("analysis_window_days", 7)

    async def _run(
        self,
        videos: List[Video],
        historical_metrics: Optional[Dict[int, List[VideoMetrics]]] = None,
    ) -> Dict[str, Any]:
        """Detect trending videos from a list."""
        trending_videos = []
        established_videos = []

        for video in videos:
            trend_info = await self._analyze_trend(video, historical_metrics or {})
            if trend_info.get("is_trending"):
                trending_videos.append({
                    "video": video,
                    "trend_info": trend_info,
                })
            else:
                established_videos.append({
                    "video": video,
                    "trend_info": trend_info,
                })

        return {
            "data": {
                "trending_videos": trending_videos,
                "established_videos": established_videos,
            },
            "message": f"Found {len(trending_videos)} trending videos out of {len(videos)}",
            "confidence": min(1.0, len(trending_videos) / max(len(videos), 1)),
        }

    async def _analyze_trend(
        self,
        video: Video,
        historical_metrics: Dict[int, List[VideoMetrics]],
    ) -> Dict[str, Any]:
        """Analyze the trend pattern for a single video."""
        now = datetime.utcnow()
        trend_info = {
            "is_trending": False,
            "growth_rate": 0.0,
            "velocity": "established",
            "days_old": 0,
            "view_count": video.verified_view_count or 0,
        }

        # Calculate video age
        if video.published_at:
            trend_info["days_old"] = (now - video.published_at).days

        # Get metrics for analysis
        metrics = historical_metrics.get(video.id, [])

        if len(metrics) >= 2:
            # Calculate growth rate
            sorted_metrics = sorted(metrics, key=lambda m: m.captured_at, reverse=True)
            current = sorted_metrics[0]
            previous = sorted_metrics[1]

            if previous.view_count and previous.view_count > self.min_views_for_growth:
                trend_info["growth_rate"] = (
                    (current.view_count - previous.view_count) / previous.view_count
                ) * 100

                # Determine velocity
                if trend_info["growth_rate"] > 100:
                    trend_info["velocity"] = "explosive"
                elif trend_info["growth_rate"] > 50:
                    trend_info["velocity"] = "accelerating"
                elif trend_info["growth_rate"] > 20:
                    trend_info["velocity"] = "growing"

                # Mark as trending if growth rate exceeds threshold
                trend_info["is_trending"] = trend_info["growth_rate"] > self.growth_threshold_percent

        elif video.verified_view_count and video.verified_view_count > self.min_views_for_growth:
            # New video with some views
            if trend_info["days_old"] <= 3:
                trend_info["velocity"] = "new"
                trend_info["is_trending"] = True

        return trend_info