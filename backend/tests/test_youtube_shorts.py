from unittest.mock import AsyncMock, MagicMock

import pytest

from app.discovery.providers.youtube_provider import YouTubeProvider
from app.models.source_provider_models import VideoInfo


@pytest.mark.asyncio
async def test_fetch_shorts_classifies_short_and_uses_shorts_permalink():
    provider = YouTubeProvider({"api_key": "test-key", "region_code": "IN"})
    response = MagicMock()
    response.raise_for_status = MagicMock()
    response.json.return_value = {"items": [{"id": {"videoId": "abcdefghijk"}}]}
    client = MagicMock()
    client.get = AsyncMock(return_value=response)
    provider._fetch_video_details = AsyncMock(return_value=[VideoInfo(
        title="A short", url="https://www.youtube.com/watch?v=abcdefghijk",
        platform="youtube", duration=42,
        source_metadata={"video_id": "abcdefghijk", "provider": "youtube"},
    )])

    shorts = await provider._fetch_shorts(client, 10)

    assert len(shorts) == 1
    assert shorts[0].url == "https://www.youtube.com/shorts/abcdefghijk"
    assert shorts[0].source_metadata["content_type"] == "short"
    assert shorts[0].source_metadata["media_type"] == "SHORT"
    assert shorts[0].source_metadata["is_short"] is True
    assert client.get.await_args.kwargs["params"]["regionCode"] == "IN"
    assert client.get.await_args.kwargs["params"]["videoDuration"] == "short"


@pytest.mark.asyncio
async def test_fetch_shorts_excludes_videos_over_three_minutes():
    provider = YouTubeProvider({"api_key": "test-key"})
    response = MagicMock()
    response.raise_for_status = MagicMock()
    response.json.return_value = {"items": [{"id": {"videoId": "abcdefghijk"}}]}
    client = MagicMock()
    client.get = AsyncMock(return_value=response)
    provider._fetch_video_details = AsyncMock(return_value=[VideoInfo(
        title="Long video", url="https://www.youtube.com/watch?v=abcdefghijk",
        platform="youtube", duration=181,
        source_metadata={"video_id": "abcdefghijk"},
    )])

    assert await provider._fetch_shorts(client, 10) == []


def test_deduplication_prefers_shorts_permalink_for_same_video_id():
    provider = YouTubeProvider({"api_key": "test-key"})
    regular = VideoInfo(title="Same", url="https://www.youtube.com/watch?v=abcdefghijk",
        platform="youtube", source_metadata={"video_id": "abcdefghijk"})
    short = VideoInfo(title="Same", url="https://www.youtube.com/shorts/abcdefghijk",
        platform="youtube", duration=42,
        source_metadata={"video_id": "abcdefghijk", "is_short": True, "content_type": "short"})

    unique = provider._deduplicate_videos([regular, short])

    assert len(unique) == 1
    assert unique[0].url.endswith("/shorts/abcdefghijk")


def test_mix_returns_both_shorts_and_regular_videos_with_limit():
    provider = YouTubeProvider({"api_key": "test-key"})
    shorts = [VideoInfo(title=f"Short {i}", url=f"https://youtube.com/shorts/shortid{i:04d}",
        platform="youtube", source_metadata={"video_id": f"shortid{i:04d}", "is_short": True}) for i in range(6)]
    regular = [VideoInfo(title=f"Video {i}", url=f"https://youtube.com/watch?v=videoid{i:04d}",
        platform="youtube", source_metadata={"video_id": f"videoid{i:04d}"}) for i in range(6)]

    mixed = provider._mix_regular_and_shorts(regular, shorts, 10)

    assert len(mixed) == 10
    assert sum(bool(v.source_metadata.get("is_short")) for v in mixed) == 5



def test_youtube_video_parser_maps_like_and_comment_counts():
    from app.discovery.providers.youtube_provider import YouTubeProvider
    provider = YouTubeProvider({"api_key": "test-key"})
    video = provider._parse_video_item({
        "id": "abcdefghijk",
        "snippet": {"title": "Test video", "publishedAt": "2026-12-01T10:00:00Z",
                    "thumbnails": {"high": {"url": "https://img.youtube.com/vi/abcdefghijk/hqdefault.jpg"}}},
        "statistics": {"viewCount": "1000000", "likeCount": "45000", "commentCount": "1800"},
        "contentDetails": {"duration": "PT2M"},
    })
    assert video is not None
    assert video.view_count == 1000000
    assert video.like_count == 45000
    assert video.comment_count == 1800
    assert video.source_metadata["metrics_source"] == "youtube_data_api"
    assert video.source_metadata["published_at_source"] == "youtube_data_api"


def test_youtube_video_parser_keeps_disabled_metrics_null():
    from app.discovery.providers.youtube_provider import YouTubeProvider
    provider = YouTubeProvider({"api_key": "test-key"})
    video = provider._parse_video_item({"id": "abcdefghijk", "snippet": {"title": "Test video"},
                                       "statistics": {"viewCount": "100"}, "contentDetails": {}})
    assert video is not None
    assert video.like_count is None
    assert video.comment_count is None


@pytest.mark.asyncio
async def test_enrich_external_rss_youtube_item_with_official_statistics():
    from datetime import datetime, timezone
    provider = YouTubeProvider({"api_key": "test-key"})
    item = VideoInfo(
        title="RSS-discovered video", url="https://www.youtube.com/watch?v=external12345",
        platform="youtube", published_at=datetime.now(timezone.utc),
        source_metadata={"provider": "rss_feed"},
    )
    detail = VideoInfo(
        title="Official details", url="https://www.youtube.com/watch?v=external12345",
        platform="youtube", view_count=1000000, like_count=45000, comment_count=1800,
        thumbnail_url="https://img.youtube.com/vi/external12345/hqdefault.jpg",
        published_at=datetime.now(timezone.utc),
        source_metadata={"provider": "youtube", "video_id": "external12345",
                         "metrics_source": "youtube_data_api",
                         "view_count_source": "youtube_data_api",
                         "like_count_source": "youtube_data_api",
                         "comment_count_source": "youtube_data_api"},
    )
    provider._fetch_video_details = AsyncMock(return_value=[detail])
    enriched = await provider.enrich_external_youtube_videos([item])
    assert enriched == 1
    assert item.view_count == 1000000
    assert item.like_count == 45000
    assert item.comment_count == 1800
    assert item.source_metadata["metrics_source"] == "youtube_data_api"
    provider._fetch_video_details.assert_awaited_once()


def test_extract_youtube_id_from_shorts_and_watch_urls():
    assert YouTubeProvider.extract_video_id(VideoInfo(
        title="Short", url="https://www.youtube.com/shorts/abc123", platform="youtube")) == "abc123"
    assert YouTubeProvider.extract_video_id(VideoInfo(
        title="Watch", url="https://youtu.be/xyz987", platform="youtube")) == "xyz987"
