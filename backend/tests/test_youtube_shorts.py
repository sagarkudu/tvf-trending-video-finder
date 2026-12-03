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
