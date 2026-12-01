"""Tests for viral scoring algorithm."""

import pytest
from datetime import datetime, timedelta

from app.models.video_models import Video, VideoMetrics
from app.services.scoring import ViralScorer, calculate_video_score


class TestViralScoring:
    """Test viral scoring calculations."""

    def create_test_video(self, **kwargs) -> Video:
        """Create a test video with defaults."""
        defaults = {
            "id": 1,
            "title": "Test Video",
            "original_url": "https://youtube.com/watch?v=test",
            "status": "verified",
            "published_at": datetime.utcnow() - timedelta(days=1),
        }
        defaults.update(kwargs)
        return Video(**defaults)

    def create_test_metrics(self, video_id: int, **kwargs) -> VideoMetrics:
        """Create test metrics."""
        defaults = {
            "id": 1,
            "video_id": video_id,
            "view_count": 100000,
            "like_count": 5000,
            "comment_count": 500,
            "share_count": 100,
            "captured_at": datetime.utcnow(),
        }
        defaults.update(kwargs)
        return VideoMetrics(**defaults)

    def test_view_growth_high_growth(self):
        """Test view growth score for high growth videos."""
        video = self.create_test_video()
        current = self.create_test_metrics(1, view_count=100000)
        historical = [
            self.create_test_metrics(1, view_count=50000, captured_at=datetime.utcnow() - timedelta(days=7)),
            self.create_test_metrics(1, view_count=100000, captured_at=datetime.utcnow()),
        ]

        scorer = ViralScorer()
        score = scorer._calculate_view_growth(video, current, historical)
        assert score > 50  # High growth should score well

    def test_view_growth_no_history(self):
        """Test view growth with no historical data."""
        video = self.create_test_video(verified_view_count=500000)
        current = self.create_test_metrics(1, view_count=500000)

        scorer = ViralScorer()
        score = scorer._calculate_view_growth(video, current, [])
        assert 0 < score < 100  # Should estimate based on scale

    def test_engagement_rate_high(self):
        """Test engagement rate score for high engagement."""
        video = self.create_test_video(verified_view_count=100000, verified_like_count=10000, verified_comment_count=1000)
        current = self.create_test_metrics(1, view_count=100000, like_count=10000, comment_count=1000)

        scorer = ViralScorer()
        score = scorer._calculate_engagement_rate(video, current)
        assert score > 80  # 10%+ engagement should be high

    def test_recency_new_video(self):
        """Test recency score for new videos."""
        video = self.create_test_video(published_at=datetime.utcnow())
        scorer = ViralScorer()
        score = scorer._calculate_recency(video.published_at)
        assert score == 100

    def test_recency_old_video(self):
        """Test recency score for old videos."""
        video = self.create_test_video(published_at=datetime.utcnow() - timedelta(days=400))
        scorer = ViralScorer()
        score = scorer._calculate_recency(video.published_at)
        assert score == 5

    def test_cross_source_signals(self):
        """Test cross-source signals scoring."""
        scorer = ViralScorer()
        assert scorer._calculate_cross_source_signals(1) == 50
        assert scorer._calculate_cross_source_signals(2) == 70
        assert scorer._calculate_cross_source_signals(3) == 85
        assert scorer._calculate_cross_source_signals(5) == 100

    def test_full_score_calculation(self):
        """Test complete viral score calculation."""
        video = self.create_test_video(
            verified_view_count=1000000,
            verified_like_count=50000,
            verified_comment_count=5000,
        )
        current = self.create_test_metrics(1, view_count=1000000, like_count=50000, comment_count=5000)
        historical = [
            self.create_test_metrics(1, view_count=500000, captured_at=datetime.utcnow() - timedelta(days=3)),
        ]

        factors = calculate_video_score(
            video,
            current_metrics=current,
            historical_metrics=historical,
            cross_source_signals=2,
            topic_trend_score=75,
        )

        assert factors.total_score > 0
        assert factors.total_score <= 100
        assert 0 <= factors.confidence <= 1

    def test_confidence_calculation(self):
        """Test confidence scoring based on data availability."""
        video = self.create_test_video(
            verified_view_count=100000,
            verified_like_count=5000,
            verified_comment_count=500,
        )
        current = self.create_test_metrics(1, view_count=100000, like_count=5000, comment_count=500)
        historical = [
            self.create_test_metrics(1, view_count=50000, captured_at=datetime.utcnow() - timedelta(days=3)),
        ]

        scorer = ViralScorer()
        confidence = scorer._calculate_confidence(video, current, historical)
        assert confidence > 0.5  # Good data should have decent confidence


class TestRanking:
    """Test video ranking."""

    def test_rank_videos_by_score(self):
        """Test ranking videos by viral score."""
        from app.services.scoring import rank_videos_by_score, ViralScoreFactors

        videos = [
            Video(id=1, title="Video 1", original_url="https://test1.com", status="verified"),
            Video(id=2, title="Video 2", original_url="https://test2.com", status="verified"),
            Video(id=3, title="Video 3", original_url="https://test3.com", status="verified"),
        ]

        scores = {
            1: ViralScoreFactors(total_score=80),
            2: ViralScoreFactors(total_score=95),
            3: ViralScoreFactors(total_score=60),
        }

        ranked = rank_videos_by_score(videos, scores, limit=2)
        assert ranked == [2, 1]  # Highest scores first
