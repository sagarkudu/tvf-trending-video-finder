"""Viral scoring algorithm for video ranking."""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
import math

from app.models.video_models import Video, VideoMetrics
from app.core.config import settings


@dataclass
class ViralScoreFactors:
    """Individual factor scores for viral calculation."""
    view_growth_score: float = 0.0
    engagement_rate_score: float = 0.0
    engagement_growth_score: float = 0.0
    recency_score: float = 0.0
    cross_source_score: float = 0.0
    topic_momentum_score: float = 0.0
    total_score: float = 0.0
    confidence: float = 1.0


class ViralScorer:
    """
    Calculates viral scores for videos based on multiple factors.

    Scoring factors (normalized to 0-100 scale):
    - View growth velocity: 30%
    - Engagement rate: 20%
    - Engagement growth: 15%
    - Content recency: 15%
    - Cross-source popularity: 10%
    - Topic momentum: 10%
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize scorer with optional configuration."""
        self.config = config or {}

        # Weights from configuration
        self.view_growth_weight = self.config.get(
            "view_growth_weight",
            settings.VIEW_GROWTH_WEIGHT
        )
        self.engagement_rate_weight = self.config.get(
            "engagement_rate_weight",
            settings.ENGAGEMENT_RATE_WEIGHT
        )
        self.engagement_growth_weight = self.config.get(
            "engagement_growth_weight",
            settings.ENGAGEMENT_GROWTH_WEIGHT
        )
        self.recency_weight = self.config.get(
            "recency_weight",
            settings.RECENCY_WEIGHT
        )
        self.cross_source_weight = self.config.get(
            "cross_source_weight",
            settings.CROSS_SOURCE_WEIGHT
        )
        self.topic_momentum_weight = self.config.get(
            "topic_momentum_weight",
            settings.TOPIC_MOMENTUM_WEIGHT
        )

    def calculate(
        self,
        video: Video,
        current_metrics: Optional[VideoMetrics] = None,
        historical_metrics: Optional[List[VideoMetrics]] = None,
        cross_source_signals: int = 1,
        topic_trend_score: float = 50.0,
    ) -> ViralScoreFactors:
        """
        Calculate viral score for a video.

        Args:
            video: Video to score
            current_metrics: Current engagement metrics
            historical_metrics: Historical metrics for growth calculation
            cross_source_signals: Number of sources where video appeared
            topic_trend_score: Score for topic momentum (0-100)

        Returns:
            ViralScoreFactors with all calculated scores
        """
        factors = ViralScoreFactors()

        # Calculate individual factors
        factors.view_growth_score = self._calculate_view_growth(
            video, current_metrics, historical_metrics
        )
        factors.engagement_rate_score = self._calculate_engagement_rate(
            video, current_metrics
        )
        factors.engagement_growth_score = self._calculate_engagement_growth(
            historical_metrics
        )
        factors.recency_score = self._calculate_recency(video.published_at)
        factors.cross_source_score = self._calculate_cross_source_signals(cross_source_signals)
        factors.topic_momentum_score = max(0, min(100, topic_trend_score))

        # Calculate weighted total
        factors.total_score = (
            factors.view_growth_score * self.view_growth_weight +
            factors.engagement_rate_score * self.engagement_rate_weight +
            factors.engagement_growth_score * self.engagement_growth_weight +
            factors.recency_score * self.recency_weight +
            factors.cross_source_score * self.cross_source_weight +
            factors.topic_momentum_score * self.topic_momentum_weight
        )

        # Calculate confidence based on data availability
        factors.confidence = self._calculate_confidence(
            video, current_metrics, historical_metrics
        )

        return factors

    def _calculate_view_growth(
        self,
        video: Video,
        current_metrics: Optional[VideoMetrics],
        historical_metrics: Optional[List[VideoMetrics]],
    ) -> float:
        """
        Calculate view growth velocity score.

        Returns 0-100 score based on growth rate and scale.
        """
        if not historical_metrics or len(historical_metrics) < 2:
            if current_metrics and current_metrics.view_count:
                # No history - estimate based on scale with lower confidence
                views = current_metrics.view_count or 0
                if views > 1000000:
                    return 80.0  # High scale
                elif views > 100000:
                    return 60.0
                elif views > 10000:
                    return 40.0
                else:
                    return 20.0  # Low scale
            return 0.0

        # Sort metrics by time (newest first)
        sorted_metrics = sorted(historical_metrics, key=lambda m: m.captured_at, reverse=True)

        # Calculate growth rates
        current = sorted_metrics[0]
        previous = sorted_metrics[1] if len(sorted_metrics) > 1 else sorted_metrics[0]

        if not current or not previous:
            return 0.0

        # View growth rate
        view_growth = 0.0
        if current.view_count and previous.view_count and previous.view_count > 0:
            view_growth = ((current.view_count - previous.view_count) / previous.view_count) * 100

        # Normalize to 0-100 scale
        # Very high growth (>500%) = 100
        # High growth (100-500%) = 80-100
        # Moderate growth (20-100%) = 50-80
        # Low growth (5-20%) = 30-50
        # Minimal growth (<5%) = 0-30

        if view_growth > 500:
            return 100.0
        elif view_growth > 100:
            return 90.0
        elif view_growth > 50:
            return 75.0
        elif view_growth > 20:
            return 60.0
        elif view_growth > 5:
            return 40.0
        elif view_growth > 0:
            return 20.0
        else:
            return 10.0  # Minimal positive growth

    def _calculate_engagement_rate(
        self,
        video: Video,
        current_metrics: Optional[VideoMetrics],
    ) -> float:
        """
        Calculate engagement rate score.

        Engagement rate = (likes + comments + shares) / views * 100
        """
        if not current_metrics:
            if video.verified_like_count or video.verified_comment_count:
                # Use verified counts
                engagement = (video.verified_like_count or 0) + (video.verified_comment_count or 0)
                if video.verified_view_count and video.verified_view_count > 0:
                    rate = (engagement / video.verified_view_count) * 100
                else:
                    rate = 0
            else:
                return 0.0
        else:
            engagement = (
                (current_metrics.like_count or 0) +
                (current_metrics.comment_count or 0) +
                (current_metrics.share_count or 0)
            )
            if current_metrics.view_count and current_metrics.view_count > 0:
                rate = (engagement / current_metrics.view_count) * 100
            else:
                rate = 0

        # Normalize: 10%+ = 100, 5-10% = 80, 2-5% = 60, 1-2% = 40, <1% = 20
        if rate >= 10.0:
            return 100.0
        elif rate >= 5.0:
            return 85.0
        elif rate >= 2.0:
            return 70.0
        elif rate >= 1.0:
            return 50.0
        elif rate > 0:
            return 30.0
        else:
            return 10.0 if engagement > 0 else 0.0

    def _calculate_engagement_growth(
        self,
        historical_metrics: Optional[List[VideoMetrics]],
    ) -> float:
        """Calculate engagement growth velocity."""
        if not historical_metrics or len(historical_metrics) < 2:
            return 50.0  # Default middle score when no history

        sorted_metrics = sorted(historical_metrics, key=lambda m: m.captured_at)

        if len(sorted_metrics) < 2:
            return 50.0

        current = sorted_metrics[-1]
        previous = sorted_metrics[0]

        if not current or not previous:
            return 0.0

        # Calculate engagement growth
        current_engagement = (
            (current.like_count or 0) +
            (current.comment_count or 0) +
            (current.share_count or 0)
        )
        previous_engagement = (
            (previous.like_count or 0) +
            (previous.comment_count or 0) +
            (previous.share_count or 0)
        )

        if previous_engagement > 0:
            growth_rate = ((current_engagement - previous_engagement) / previous_engagement) * 100
        else:
            growth_rate = 100.0 if current_engagement > 0 else 0.0

        # Normalize to 0-100
        return max(0, min(100, 50 + (growth_rate / 3)))

    def _calculate_recency(self, published_at: Optional[datetime]) -> float:
        """
        Calculate recency score based on publication date.

        Newer content gets higher scores.
        """
        if not published_at:
            return 10.0  # Unknown age gets low score

        now = datetime.utcnow()
        age = now - published_at
        days_old = age.days

        # Normalize: Published today = 100, < 1 week = 80, < 1 month = 60, < 3 months = 40, < 1 year = 20
        if days_old <= 1:
            return 100.0
        elif days_old <= 3:
            return 90.0
        elif days_old <= 7:
            return 80.0
        elif days_old <= 14:
            return 70.0
        elif days_old <= 30:
            return 60.0
        elif days_old <= 90:
            return 40.0
        elif days_old <= 180:
            return 25.0
        elif days_old <= 365:
            return 15.0
        else:
            return 5.0

    def _calculate_cross_source_signals(self, signal_count: int) -> float:
        """
        Calculate score based on cross-source popularity signals.

        Videos appearing on multiple sources get higher scores.
        """
        if signal_count >= 5:
            return 100.0
        elif signal_count >= 3:
            return 85.0
        elif signal_count >= 2:
            return 70.0
        elif signal_count >= 1:
            return 50.0
        else:
            return 0.0

    def _calculate_confidence(
        self,
        video: Video,
        current_metrics: Optional[VideoMetrics],
        historical_metrics: Optional[List[VideoMetrics]],
    ) -> float:
        """
        Calculate confidence in the score based on data availability.

        Returns 0-1 score.
        """
        confidence = 1.0

        # Penalize for missing data
        if not current_metrics:
            confidence -= 0.3

        if video.verified_view_count is None:
            confidence -= 0.2

        if video.verified_like_count is None:
            confidence -= 0.1

        if video.verified_comment_count is None:
            confidence -= 0.1

        if len(historical_metrics or []) < 2:
            confidence -= 0.2

        return max(0.0, min(1.0, confidence))


def calculate_video_score(
    video: Video,
    current_metrics: Optional[VideoMetrics] = None,
    historical_metrics: Optional[List[VideoMetrics]] = None,
    cross_source_signals: int = 1,
    topic_trend_score: float = 50.0,
) -> ViralScoreFactors:
    """Convenience function to calculate viral score."""
    scorer = ViralScorer()
    return scorer.calculate(
        video, current_metrics, historical_metrics,
        cross_source_signals, topic_trend_score
    )


def rank_videos_by_score(
    videos: List[Video],
    scores: Dict[int, ViralScoreFactors],  # video_id -> score
    limit: int = 10,
) -> List[int]:
    """
    Rank videos by their viral scores.

    Args:
        videos: List of videos to rank
        scores: Dictionary mapping video_id to ViralScoreFactors
        limit: Maximum number of videos to return

    Returns:
        List of video IDs in ranked order
    """
    def get_score(video: Video) -> float:
        score_data = scores.get(video.id)
        if score_data:
            return score_data.total_score
        return 0.0

    # Sort videos by score (descending)
    sorted_videos = sorted(videos, key=get_score, reverse=True)

    return [v.id for v in sorted_videos[:limit]]