"""Tests for AI agents."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime

from app.agents.discovery_agent import MultiSourceDiscoveryAgent
from app.agents.verification_agent import VideoVerificationAgent
from app.agents.metadata_agent import MetadataExtractionAgent
from app.agents.content_analysis_agent import ContentAnalysisAgent
from app.agents.trend_detection_agent import ViralTrendDetectionAgent
from app.agents.ranking_agent import ViralRankingAgent
from app.agents.quality_agent import QualityAssuranceAgent
from app.agents.insights_agent import AIIntelligenceAgent
from app.models.source_provider_models import VideoInfo
from app.models.video_models import Video, VideoMetrics, VideoStatus


class TestMultiSourceDiscoveryAgent:
    """Tests for MultiSourceDiscoveryAgent."""

    @pytest.fixture
    def agent(self):
        return MultiSourceDiscoveryAgent({
            "max_providers": 3,
            "max_results_per_provider": 10,
        })

    def test_deduplicate_videos(self, agent):
        """Test video deduplication."""
        videos = [
            VideoInfo(title="Video 1", url="https://youtube.com/watch?v=abc", platform="youtube"),
            VideoInfo(title="Video 2", url="https://youtube.com/watch?v=def", platform="youtube"),
            VideoInfo(title="Video 1 Duplicate", url="https://youtube.com/watch?v=abc", platform="youtube"),
        ]
        unique = agent._deduplicate_videos(videos)
        assert len(unique) == 2


class TestVideoVerificationAgent:
    """Tests for VideoVerificationAgent."""

    @pytest.fixture
    def agent(self):
        return VideoVerificationAgent({
            "timeout_seconds": 10,
            "max_videos": 20,
        })

    @pytest.mark.asyncio
    async def test_verify_single_video_success(self, agent):
        """Test successful video verification."""
        video = VideoInfo(
            title="Test Video",
            url="https://youtube.com/watch?v=test",
            thumbnail_url="https://img.youtube.com/vi/test/maxresdefault.jpg",
            platform="youtube",
            source_metadata={"provider": "youtube", "video_id": "test"},
        )

        from unittest.mock import AsyncMock
        client = MagicMock()
        response = MagicMock(status_code=200)
        client.head = AsyncMock(return_value=response)
        result = await agent._verify_single_video(client, video, True)
        assert result["status"] == "verified"
        assert result["confidence"] == 0.9

    @pytest.mark.asyncio
    async def test_verify_single_video_failed(self, agent):
        """Test failed video verification."""
        video = VideoInfo(
            title="Test Video",
            url="https://invalid.com/video",
            thumbnail_url="https://invalid.com/thumb.jpg",
            platform="unknown",
        )

        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = Exception("Connection failed")

            with patch('httpx.AsyncClient.head') as mock_head:
                mock_head.side_effect = Exception("Connection failed")

                result = await agent._verify_single_video(
                    MagicMock(), video, True
                )
                assert result["status"] == "rejected"
                assert result["confidence"] == 0.0


class TestMetadataExtractionAgent:
    """Tests for MetadataExtractionAgent."""

    @pytest.fixture
    def agent(self):
        return MetadataExtractionAgent()

    def test_validate_video_info(self, agent):
        """Test video info validation."""
        valid_video = VideoInfo(title="Test", url="https://youtube.com/watch?v=test", platform="youtube")
        invalid_video = VideoInfo(title="", url="https://youtube.com/watch?v=test", platform="youtube")
        invalid_video2 = VideoInfo(title="Test", url="", platform="youtube")

        assert agent._validate_video_info(valid_video) is True
        assert agent._validate_video_info(invalid_video) is False
        assert agent._validate_video_info(invalid_video2) is False

    def test_normalize_platform(self, agent):
        """Test platform normalization."""
        assert agent.normalize_platform("youtube.com") == "youtube"
        assert agent.normalize_platform("youtu.be") == "youtube"
        assert agent.normalize_platform("vimeo.com") == "vimeo"
        assert agent.normalize_platform("tiktok.com") == "tiktok"
        assert agent.normalize_platform("unknown.com") == "unknown.com"


class TestContentAnalysisAgent:
    """Tests for ContentAnalysisAgent."""

    @pytest.fixture
    def agent(self):
        return ContentAnalysisAgent()

    def test_categorize_technology(self, agent):
        """Test technology categorization."""
        category = agent._categorize("New AI breakthrough in machine learning", ["ai", "ml"])
        assert category == "technology"

    def test_categorize_gaming(self, agent):
        """Test gaming categorization."""
        category = agent._categorize("Best gaming setup 2024", ["gaming", "setup"])
        assert category == "gaming"

    def test_categorize_science(self, agent):
        """Test science categorization."""
        category = agent._categorize("SpaceX rocket launch successful", ["spacex", "launch"])
        assert category == "science"

    def test_extract_keywords(self, agent):
        """Test keyword extraction."""
        keywords = agent._extract_keywords("AI machine learning breakthrough technology innovation")
        assert len(keywords) > 0
        assert "machine" in keywords or "learning" in keywords

    def test_generate_summary(self, agent):
        """Test summary generation."""
        summary = agent._generate_summary("Very Long Title That Exceeds The Character Limit For Testing", "Description")
        assert len(summary) <= 150


class TestViralTrendDetectionAgent:
    """Tests for ViralTrendDetectionAgent."""

    @pytest.fixture
    def agent(self):
        return ViralTrendDetectionAgent({
            "growth_threshold_percent": 20,
        })

    @pytest.mark.asyncio
    async def test_analyze_trend_new_video(self, agent):
        """Test trend analysis for new video."""
        video = Video(
            id=1,
            title="New Viral Video",
            original_url="https://test.com",
            published_at=datetime.utcnow() - timedelta(days=1),
            verified_view_count=100000,
            status=VideoStatus.VERIFIED,
        )

        result = await agent._analyze_trend(video, {})
        assert result["is_trending"] is True
        assert result["velocity"] == "new"

    @pytest.mark.asyncio
    async def test_analyze_trend_growing_video(self, agent):
        """Test trend analysis for growing video."""
        video = Video(
            id=1,
            title="Growing Video",
            original_url="https://test.com",
            published_at=datetime.utcnow() - timedelta(days=5),
            verified_view_count=50000,
            status=VideoStatus.VERIFIED,
        )

        historical = [
            VideoMetrics(id=1, video_id=1, view_count=10000, captured_at=datetime.utcnow() - timedelta(days=7)),
            VideoMetrics(id=2, video_id=1, view_count=50000, captured_at=datetime.utcnow()),
        ]

        result = await agent._analyze_trend(video, {1: historical})
        assert result["growth_rate"] > 20
        assert result["is_trending"] is True


class TestViralRankingAgent:
    """Tests for ViralRankingAgent."""

    @pytest.fixture
    def agent(self):
        return ViralRankingAgent({
            "max_rankings": 10,
            "score_threshold": 50,
        })

    @pytest.mark.asyncio
    async def test_rank_videos(self, agent):
        """Test video ranking."""
        videos = [
            Video(id=1, title="Video 1", original_url="https://test1.com", status="verified"),
            Video(id=2, title="Video 2", original_url="https://test2.com", status="verified"),
            Video(id=3, title="Video 3", original_url="https://test3.com", status="verified"),
        ]

        # Mock scoring
        with patch('app.agents.ranking_agent.calculate_video_score') as mock_score:
            mock_score.side_effect = [
                MagicMock(total_score=80),
                MagicMock(total_score=95),
                MagicMock(total_score=60),
            ]

            result = await agent._run(videos)
            assert len(result["data"]["ranked_videos"]) == 3  # All three scores are >= 50
            assert result["data"]["ranked_videos"][0]["score"] == 95


class TestQualityAssuranceAgent:
    """Tests for QualityAssuranceAgent."""

    @pytest.fixture
    def agent(self):
        return QualityAssuranceAgent({
            "min_verified_ratio": 0.8,
            "max_total_results": 10,
        })

    @pytest.mark.asyncio
    async def test_validate_verified_video(self, agent):
        """Test validation of verified video."""
        video = Video(
            id=1,
            title="Verified Video",
            original_url="https://test.com",
            status=VideoStatus.VERIFIED,
            verification_confidence=0.9,
        )
        assert await agent._validate_video(video) is True

    @pytest.mark.asyncio
    async def test_reject_unverified_video(self, agent):
        """Test rejection of unverified video."""
        video = Video(
            id=1,
            title="Unverified Video",
            original_url="https://test.com",
            status=VideoStatus.PENDING,
            verification_confidence=0.3,
        )
        assert await agent._validate_video(video) is False


class TestAIIntelligenceAgent:
    """Tests for AIIntelligenceAgent."""

    @pytest.fixture
    def agent(self):
        return AIIntelligenceAgent({
            "max_insights": 5,
        })

    def test_analyze_topics(self, agent):
        """Test topic analysis."""
        videos = [
            Video(id=1, title="Video 1", original_url="https://test1.com", tags=["ai", "tech"], category="technology"),
            Video(id=2, title="Video 2", original_url="https://test2.com", tags=["ai", "ml"], category="technology"),
            Video(id=3, title="Video 3", original_url="https://test3.com", tags=["gaming"], category="gaming"),
        ]
        topics = agent._analyze_topics(videos)
        assert len(topics) > 0
        assert any("ai" in t.lower() for t in topics)

    def test_generate_trend_explanations(self, agent):
        """Test trend explanation generation."""
        videos = [
            Video(
                id=1,
                title="AI Breakthrough in Machine Learning",
                original_url="https://test.com",
                verified_view_count=2000000,
                category="technology",
                published_at=datetime.utcnow() - timedelta(days=1),
            )
        ]
        explanations = agent._generate_trend_explanations(videos)
        assert len(explanations) > 0
        assert "AI" in explanations[0] or "artificial" in explanations[0].lower()


# Missing imports for tests
from datetime import timedelta
from unittest.mock import MagicMock
