import pytest
from app.discovery.providers.socialcrawl_provider import SocialCrawlProvider


@pytest.mark.asyncio
async def test_socialcrawl_reports_missing_credentials():
    provider = SocialCrawlProvider({"api_key": ""})
    result = await provider.discover_videos(limit=10)
    assert result.success is False
    assert "SOCIALCRAWL_API_KEY" in result.error_message


@pytest.mark.asyncio
async def test_socialcrawl_uses_documented_trending_and_search_endpoints(monkeypatch):
    calls = []

    class FakeResponse:
        def __init__(self, rows): self.rows = rows
        def raise_for_status(self): return None
        def json(self): return {"success": True, "data": {"items": self.rows}}

    class FakeClient:
        def __init__(self, *args, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, params=None, headers=None, **kwargs):
            calls.append((url, params or {}))
            if url.endswith("/instagram/reels/trending"):
                return FakeResponse([{"post": {"id": "ig1", "url": "https://www.instagram.com/reel/abc/", "caption": "Trending Reel", "published_at": "2026-12-10T10:00:00Z", "author": {"username": "creator"}}}])
            if url.endswith("/instagram/search/reels"):
                return FakeResponse([{"post": {"id": "ig2", "url": "https://www.instagram.com/reel/def/", "caption": "Search Reel", "media_type": "reel"}}])
            if url.endswith("/instagram/search/popular"):
                return FakeResponse([{"post": {"id": "ig3", "url": "https://www.instagram.com/p/ghi/", "caption": "Photo post"}}])
            if url.endswith("/facebook/search/videos"):
                return FakeResponse([
                    {"post": {"id": "fb1", "url": "https://www.facebook.com/reel/123", "text": "Facebook Reel", "ext": {"post_type": "reel"}}},
                    {"post": {"id": "fb2", "url": "https://www.facebook.com/watch/?v=456", "text": "Facebook video", "media_type": "video", "engagement": {"views": 100}}},
                    {"post": {"id": "fb3", "url": "https://www.facebook.com/page/posts/789", "text": "Ordinary text post"}},
                ])
            raise AssertionError(url)

    monkeypatch.setattr("app.discovery.providers.socialcrawl_provider.httpx.AsyncClient", FakeClient)
    provider = SocialCrawlProvider({"api_key": "test"})
    result = await provider.discover_videos(limit=10)

    assert result.success is True
    assert {v.platform for v in result.videos} == {"instagram", "facebook"}
    assert any(v.source_metadata.get("trend_scope") == "platform_trending" for v in result.videos)
    assert any(v.platform == "facebook" and v.source_metadata["content_type"] == "reel" for v in result.videos)
    assert any(v.platform == "facebook" and v.source_metadata["content_type"] == "video" for v in result.videos)
    assert not any("/p/ghi" in v.url for v in result.videos)
    assert any(url.endswith("/instagram/reels/trending") for url, _ in calls)
    assert any(url.endswith("/facebook/search/videos") for url, _ in calls)
    assert result.source_diagnostics["facebook_global_trending_available"] is False


@pytest.mark.asyncio
async def test_socialcrawl_parses_documented_nested_post_media_and_root_pagination(monkeypatch):
    calls = []

    class FakeResponse:
        status_code = 200
        content = b"{}"
        def __init__(self, payload): self.payload = payload
        def raise_for_status(self): return None
        def json(self): return self.payload

    class FakeClient:
        def __init__(self, *args, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, params=None, headers=None, **kwargs):
            calls.append((url, params or {}, headers or {}))
            if url.endswith("/instagram/reels/trending"):
                return FakeResponse({"success": True, "data": {"items": [{"post": {
                    "id": "ig-trending", "url": "https://www.instagram.com/reel/xyz/",
                    "content": {"text": "Trending reel about a movie trailer", "thumbnail_url": "https://cdn.example/ig.jpg", "media_urls": "https://cdn.example/ig.mp4"},
                    "author": {"display_name": "Creator"}, "engagement": {"views": 1200, "likes": 120, "comments": 12},
                    "published_at": "2026-12-10T12:00:00Z", "ext": {"media_type": "video"}
                }, "computed": {"content_category": "entertainment"}}]}})
            if url.endswith("/instagram/search/reels"):
                return FakeResponse({"success": True, "data": {"items": []}})
            if url.endswith("/instagram/search/popular"):
                return FakeResponse({"success": True, "data": {"items": [{"post": {
                    "id": "ig-video", "url": "https://www.instagram.com/p/standard-video/",
                    "content": {"text": "Standard video", "thumbnail_url": "https://cdn.example/ig-standard.jpg", "media_urls": "https://cdn.example/standard.mp4"},
                    "engagement": {"views": 900, "likes": 90, "comments": 9},
                    "ext": {"media_type": "video"}
                }}]}})
            if url.endswith("/facebook/search/videos"):
                if (params or {}).get("cursor") == "fb-cursor-2":
                    return FakeResponse({"success": True, "data": {"items": [{"post": {
                        "id": "fb-reel", "url": "https://www.facebook.com/reel/67890/",
                        "content": {"text": "Facebook Reel", "thumbnail_url": "https://cdn.example/fb-reel.jpg"},
                        "ext": {"post_type": "reel"}
                    }}]}, "pagination": {"has_more": False, "next_cursor": None}})
                return FakeResponse({"success": True, "data": {"items": [{"post": {
                    "id": "fb-video", "url": "https://www.facebook.com/creator/videos/12345/",
                    "content": {"text": "Facebook movie trailer video", "thumbnail_url": "https://cdn.example/fb.jpg", "media_urls": "https://cdn.example/fb.mp4"},
                    "author": {"display_name": "FB Creator"}, "engagement": {"views": 4500, "likes": 450, "comments": 45}, "ext": {"author_id": "abc"}
                }}]}, "pagination": {"has_more": True, "next_cursor": "fb-cursor-2"}})
            raise AssertionError(url)

    monkeypatch.setattr("app.discovery.providers.socialcrawl_provider.httpx.AsyncClient", FakeClient)
    provider = SocialCrawlProvider({"api_key": "test", "max_pages": 2})
    result = await provider.discover_videos(limit=10)

    assert result.success is True
    by_url = {video.url: video for video in result.videos}
    ig_reel = by_url["https://www.instagram.com/reel/xyz/"]
    assert ig_reel.thumbnail_url == "https://cdn.example/ig.jpg"
    assert ig_reel.source_metadata["provider"] == "socialcrawl"
    assert (ig_reel.view_count, ig_reel.like_count, ig_reel.comment_count) == (1200, 120, 12)
    assert ig_reel.category == "entertainment"
    ig_video = by_url["https://www.instagram.com/p/standard-video/"]
    assert ig_video.source_metadata["content_type"] == "video"
    assert (ig_video.view_count, ig_video.like_count, ig_video.comment_count) == (900, 90, 9)
    fb_video = by_url["https://www.facebook.com/creator/videos/12345/"]
    assert fb_video.thumbnail_url == "https://cdn.example/fb.jpg"
    assert (fb_video.view_count, fb_video.like_count, fb_video.comment_count) == (4500, 450, 45)
    assert fb_video.category == "entertainment"
    assert any(video.url.endswith("/reel/67890/") for video in result.videos)
    assert any(params.get("cursor") == "fb-cursor-2" for url, params, _ in calls if url.endswith("/facebook/search/videos"))
    assert any(params.get("include") == "details" for url, params, _ in calls if url.endswith("/facebook/search/videos"))
    assert any(params.get("include") == "engagement" for url, params, _ in calls if url.endswith("/instagram/search/popular"))
    assert any("Idempotency-Key" in headers for _, _, headers in calls)


@pytest.mark.asyncio
async def test_instagram_search_popular_404_uses_hashtag_video_fallback(monkeypatch):
    calls = []

    class FakeResponse:
        def __init__(self, payload, status_code=200):
            self.payload, self.status_code = payload, status_code
            self.content = b"{}"
        def raise_for_status(self):
            if self.status_code >= 400:
                import httpx
                raise httpx.HTTPStatusError("not found", request=None, response=None)
        def json(self): return self.payload

    class FakeClient:
        def __init__(self, *args, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, params=None, headers=None, **kwargs):
            calls.append((url, params or {}))
            if url.endswith("/instagram/reels/trending"):
                return FakeResponse({"success": True, "data": {"items": []}})
            if url.endswith("/instagram/search/reels"):
                return FakeResponse({"success": True, "data": {"items": []}})
            if url.endswith("/instagram/search/popular"):
                return FakeResponse({}, 404)
            if url.endswith("/instagram/search/hashtag"):
                return FakeResponse({"success": True, "data": {"items": [{"post": {
                    "id": "ig-standard", "url": "https://www.instagram.com/p/standard/",
                    "content": {"text": "A movie trailer video", "media_urls": "https://cdn.example/video.mp4"},
                    "engagement": {"likes": 50, "comments": 5}, "ext": {"media_type": "video"}
                }}]}})
            if url.endswith("/facebook/search/videos"):
                return FakeResponse({"success": True, "data": {"items": []}, "pagination": {"has_more": False}})
            raise AssertionError(url)

    monkeypatch.setattr("app.discovery.providers.socialcrawl_provider.httpx.AsyncClient", FakeClient)
    result = await SocialCrawlProvider({"api_key": "test"}).discover_videos(limit=10)
    assert any(video.platform == "instagram" and video.url.endswith("/standard/") for video in result.videos)
    assert any(url.endswith("/instagram/search/hashtag") and params.get("hashtag") == "viral" for url, params in calls)
