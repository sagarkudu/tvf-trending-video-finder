"""Tests for discovery providers."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.discovery.providers.search_engine import SearchEngineProvider
from app.discovery.providers.rss_feed import RSSFeedProvider
from app.discovery.providers.reddit_provider import RedditProvider
from app.models.source_provider_models import VideoInfo, ProviderResult


class TestSearchEngineProvider:
    """Tests for SearchEngineProvider."""

    @pytest.fixture
    def provider(self):
        return SearchEngineProvider({"timeout": 10})

    @pytest.mark.asyncio
    async def test_discover_videos_no_results(self, provider):
        """Test discovery with no results."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.text = "<html><body>No videos</body></html>"
            mock_get.return_value = mock_response

            result = await provider.discover_videos(limit=5)
            assert result.success is True
            assert result.provider_name == "search_engine"

    @pytest.mark.asyncio
    async def test_validate_video(self, provider):
        """Test video validation."""
        with patch('httpx.AsyncClient.head') as mock_head:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_head.return_value = mock_response

            valid = await provider.validate_video("https://youtube.com/watch?v=test")
            assert valid is True

            mock_response.status_code = 404
            valid = await provider.validate_video("https://youtube.com/watch?v=missing")
            assert valid is False


class TestRSSFeedProvider:
    """Tests for RSSFeedProvider."""

    @pytest.fixture
    def provider(self):
        return RSSFeedProvider({
            "feeds": {
                "test_feed": "https://example.com/feed.xml"
            },
            "timeout": 10,
        })

    @pytest.mark.asyncio
    async def test_discover_videos_empty(self, provider):
        """Test discovery with empty feed."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.text = """<?xml version="1.0"?><rss><channel></channel></rss>"""
            mock_get.return_value = mock_response

            result = await provider.discover_videos(limit=5)
            assert result.success is True
            assert len(result.videos) == 0


class TestRedditProvider:
    """Tests for RedditProvider."""

    @pytest.fixture
    def provider(self):
        return RedditProvider({
            "subreddits": ["videos"],
            "limit_per_subreddit": 5,
            "request_delay": 0,
        })

    @pytest.mark.asyncio
    async def test_is_video_url(self, provider):
        """Test video URL detection."""
        assert provider._is_video_url("https://youtube.com/watch?v=test") is True
        assert provider._is_video_url("https://vimeo.com/12345") is True
        assert provider._is_video_url("https://reddit.com/r/videos/comments/abc") is True
        assert provider._is_video_url("https://example.com/article") is False

    @pytest.mark.asyncio
    async def test_guess_category(self, provider):
        """Test category guessing."""
        assert provider._guess_category("AI breakthrough in machine learning", "") == "technology"
        assert provider._guess_category("Funny cat video compilation", "") == "comedy"
        assert provider._guess_category("SpaceX launch successful", "") == "science"
        assert provider._guess_category("Random title", "") == "other"

    def test_deduplicate_videos(self, provider):
        """Test video deduplication."""
        videos = [
            VideoInfo(title="Video 1", url="https://youtube.com/watch?v=abc", platform="youtube"),
            VideoInfo(title="Video 2", url="https://youtube.com/watch?v=def", platform="youtube"),
            VideoInfo(title="Video 1 Duplicate", url="https://youtube.com/watch?v=abc", platform="youtube"),
        ]
        unique = provider._deduplicate_videos(videos)
        assert len(unique) == 2


class TestProviderResult:
    """Tests for ProviderResult model."""

    def test_success_result(self):
        """Test successful provider result."""
        video = VideoInfo(title="Test", url="https://test.com", platform="youtube")
        result = ProviderResult(success=True, provider_name="test", videos=[video])
        assert result.success is True
        assert len(result.videos) == 1

    def test_error_result(self):
        """Test error provider result."""
        result = ProviderResult(success=False, provider_name="test", error_message="API Error")
        assert result.success is False
        assert result.error_message == "API Error"
