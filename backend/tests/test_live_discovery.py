from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.source_provider_models import VideoInfo, ProviderResult
from app.models.video_models import Video, VideoSource
from app.services.discovery_service import persist_video, video_to_api


def make_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_live_provider_video_is_normalized_without_fake_metrics():
    item = VideoInfo(
        title="Actual source result", url="https://www.youtube.com/watch?v=abc123",
        platform="youtube", view_count=12345, published_at=datetime.now(timezone.utc),
        source_metadata={"provider": "youtube", "video_id": "abc123"},
    )
    result = video_to_api(item)
    assert result["title"] == "Actual source result"
    assert result["verified_view_count"] == 12345
    assert result["verified_like_count"] is None
    assert result["source_platform"] == "youtube"
    assert result["status"] == "partially_verified"


def test_persist_video_upserts_by_canonical_url():
    db = make_session()
    try:
        first = VideoInfo(title="First title", url="https://youtu.be/abc", platform="youtube", view_count=10)
        row1 = persist_video(db, first)
        db.commit()
        second = VideoInfo(title="Updated title", url="https://youtu.be/abc", platform="youtube", view_count=20)
        row2 = persist_video(db, second)
        db.commit()
        assert row1.id == row2.id
        saved = db.query(Video).filter_by(original_url="https://youtu.be/abc").one()
        assert saved.title == "Updated title"
        assert saved.verified_view_count == 20
    finally:
        db.close()


def test_persist_video_keeps_all_provider_sources():
    db = make_session()
    try:
        item = VideoInfo(title="Cross-source video", url="https://youtube.com/watch?v=multi",
            platform="youtube", source_metadata={
                "provider": "youtube",
                "source_records": [
                    {"provider_name": "youtube", "source_metadata": {"provider": "youtube"}},
                    {"provider_name": "rss_feed", "source_metadata": {"provider": "rss_feed"}},
                ],
            })
        row = persist_video(db, item)
        db.commit()
        sources = db.query(VideoSource).filter_by(video_id=row.id).all()
        assert {source.provider_name for source in sources} == {"youtube", "rss_feed"}
    finally:
        db.close()


def test_youtube_provider_reports_missing_api_key(monkeypatch):
    import asyncio
    from app.discovery.providers.youtube_provider import YouTubeProvider
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    result = asyncio.run(YouTubeProvider({}).discover_videos(limit=3))
    assert result.success is False
    assert "API key" in result.error_message


def test_instagram_provider_requires_authorized_professional_account(monkeypatch):
    import asyncio
    from app.discovery.providers.instagram_provider import InstagramProvider
    monkeypatch.delenv("INSTAGRAM_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("INSTAGRAM_USER_ID", raising=False)
    result = asyncio.run(InstagramProvider({}).discover_videos(limit=3))
    assert result.success is False
    assert "INSTAGRAM_USER_ID" in result.error_message


def test_facebook_provider_requires_page_access(monkeypatch):
    import asyncio
    from app.discovery.providers.facebook_provider import FacebookProvider
    monkeypatch.delenv("FACEBOOK_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("FACEBOOK_PAGE_ID", raising=False)
    monkeypatch.delenv("FACEBOOK_PAGE_IDS", raising=False)
    result = asyncio.run(FacebookProvider({}).discover_videos(limit=3))
    assert result.success is False
    assert "FACEBOOK_PAGE_IDS" in result.error_message


def test_platform_parsers_preserve_only_source_returned_metrics():
    from app.discovery.providers.instagram_provider import InstagramProvider
    from app.discovery.providers.facebook_provider import FacebookProvider

    instagram = InstagramProvider({})._parse_media({
        "id": "ig-1", "media_type": "VIDEO", "permalink": "https://www.instagram.com/reel/abc/",
        "caption": "A real reel", "username": "creator", "timestamp": "2026-11-30T10:00:00Z",
        "like_count": 10, "comments_count": 2,
    }, "viral")
    assert instagram is not None
    assert instagram.view_count is None
    assert instagram.like_count == 10
    assert instagram.comment_count == 2

    facebook = FacebookProvider({})._parse_attachment(
        {"message": "Page video", "permalink_url": "https://www.facebook.com/page/posts/123",
         "created_time": "2026-11-30T10:00:00+0000"},
        {"media_type": "video", "target": {"url": "https://www.facebook.com/watch/?v=123"}},
        "page-1",
    )
    assert facebook is not None
    assert facebook.view_count is None
    assert facebook.like_count is None
    assert facebook.platform == "facebook"


def test_discover_live_persists_real_provider_payload_and_provenance():
    import asyncio
    from app.discovery.base.provider import VideoProvider
    from app.discovery.providers.registry import get_registry
    from app.services.discovery_service import discover_live

    class FakeProvider(VideoProvider):
        @property
        def provider_name(self):
            return "test_live_source"
        @property
        def display_name(self):
            return "Test live source"
        async def discover_videos(self, query=None, limit=10):
            return ProviderResult(success=True, provider_name=self.provider_name, videos=[
                VideoInfo(title="Provider-returned video", url="https://www.youtube.com/watch?v=test123",
                    platform="youtube", view_count=100, published_at=datetime.now(timezone.utc), source_metadata={"provider": self.provider_name})
            ])
        async def fetch_video_metadata(self, video_url):
            return None
        async def validate_video(self, video_url):
            return True

    db = make_session()
    registry = get_registry()
    provider = FakeProvider({})
    registry.register_provider(provider.provider_name, provider)
    try:
        result = asyncio.run(discover_live(None, 10, db, [provider.provider_name]))
        assert result["count"] == 1
        assert result["videos"][0]["title"] == "Provider-returned video"
        assert db.query(Video).filter_by(original_url="https://www.youtube.com/watch?v=test123").count() == 1
        assert db.query(VideoSource).filter_by(provider_name=provider.provider_name).count() == 1
    finally:
        registry.unregister_provider(provider.provider_name)
        db.close()


def test_live_refresh_does_not_downgrade_previously_verified_record():
    db = make_session()
    try:
        item = VideoInfo(title="Verified video", url="https://youtu.be/verified", platform="youtube", view_count=100)
        row = persist_video(db, item)
        row.status = "verified"
        row.verification_confidence = 0.95
        db.commit()
        updated = VideoInfo(title="Verified video refreshed", url="https://youtu.be/verified", platform="youtube", view_count=200)
        persist_video(db, updated)
        db.commit()
        saved = db.query(Video).filter_by(original_url="https://youtu.be/verified").one()
        assert saved.status == "verified"
        assert saved.verification_confidence == 0.95
        assert saved.verified_view_count == 200
    finally:
        db.close()


def test_discovery_rejects_generic_articles_from_video_gallery():
    from app.services.discovery_service import _is_verified_video_candidate
    article = VideoInfo(title="Research article", url="https://news.ycombinator.com/item?id=123",
                        platform="hacker_news", source_metadata={"provider": "web_indexer"})
    assert _is_verified_video_candidate(article) is False


def test_discovery_accepts_platform_video_urls_only():
    from app.services.discovery_service import _is_verified_video_candidate
    youtube = VideoInfo(title="Actual YouTube video", url="https://www.youtube.com/watch?v=abc123",
                        platform="youtube", source_metadata={"provider": "youtube"})
    instagram = VideoInfo(title="Actual Reel", url="https://www.instagram.com/reel/abc123/",
                          platform="instagram", source_metadata={"provider": "instagram", "media_type": "VIDEO"})
    facebook = VideoInfo(title="Page video", url="https://www.facebook.com/page/posts/123",
                         platform="facebook", source_metadata={"provider": "facebook", "is_video": True})
    assert _is_verified_video_candidate(youtube) is True
    assert _is_verified_video_candidate(instagram) is True
    assert _is_verified_video_candidate(facebook) is True


def test_facebook_provider_excludes_owned_page_and_uses_public_targets(monkeypatch):
    from app.discovery.providers.facebook_provider import FacebookProvider

    monkeypatch.setenv("FACEBOOK_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv("FACEBOOK_PAGE_ID", "owned-1")
    monkeypatch.setenv("FACEBOOK_OWN_PAGE_IDS", "owned-2")
    monkeypatch.setenv("FACEBOOK_PUBLIC_PAGE_IDS", "owned-1,public-1,public-2")

    provider = FacebookProvider({})
    assert provider.page_ids == ["public-1", "public-2"]
    assert provider.excluded_own_page_ids == ["owned-1"]


def test_facebook_provider_explains_missing_public_targets(monkeypatch):
    import asyncio
    from app.discovery.providers.facebook_provider import FacebookProvider

    monkeypatch.setenv("FACEBOOK_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv("FACEBOOK_PAGE_ID", "owned-1")
    monkeypatch.setenv("FACEBOOK_PUBLIC_PAGE_IDS", "")
    monkeypatch.setenv("FACEBOOK_PAGE_IDS", "")

    result = asyncio.run(FacebookProvider({}).discover_videos(limit=3))
    assert result.success is False
    assert "FACEBOOK_PUBLIC_PAGE_IDS" in result.error_message
    assert "own Page is intentionally excluded" in result.error_message



def test_trending_prefers_persisted_database_without_calling_providers():
    import asyncio
    from app.discovery.providers.registry import get_registry
    from app.services.discovery_service import discover_live

    db = make_session()
    row = Video(
        title="Stored Instagram reel",
        original_url="https://www.instagram.com/reel/reel-123/",
        source_platform="instagram",
        status="partially_verified",
        verification_confidence=0.75,
        thumbnail_url="https://cdn.example/stored-reel.jpg",
        verified_like_count=12000,
        published_at=datetime.now(timezone.utc),
    )
    db.add(row)
    db.flush()
    db.add(VideoSource(
        video_id=row.id,
        provider_name="socialcrawl",
        source_url=row.original_url,
        source_metadata={"discovery_method": "socialcrawl_public_video_search", "media_product_type": "REELS"},
        is_primary=True,
    ))
    db.commit()

    registry = get_registry()
    original_providers = registry.get_active_providers
    registry.get_active_providers = lambda: (_ for _ in ()).throw(
        AssertionError("provider APIs must not be called for a database-backed feed")
    )
    try:
        result = asyncio.run(discover_live(None, 10, db, prefer_database=True))
        assert result["cache_status"] == "database"
        assert result["count"] == 1
        assert result["videos"][0]["id"] == row.id
        assert result["videos"][0]["source_metadata"]["media_product_type"] == "REELS"
    finally:
        registry.get_active_providers = original_providers
        db.close()


def test_refreshed_reel_is_persisted_and_available_on_next_database_read():
    import asyncio
    from app.discovery.base.provider import VideoProvider, ProviderResult
    from app.discovery.providers.registry import get_registry
    from app.services.discovery_service import discover_live

    class ReelProvider(VideoProvider):
        @property
        def provider_name(self): return "test_reel_persistence"
        @property
        def display_name(self): return "Test Reel Persistence"
        async def discover_videos(self, query=None, limit=10):
            return ProviderResult(success=True, provider_name=self.provider_name, videos=[
                VideoInfo(
                    title="Persisted Reel", url="https://www.instagram.com/reel/persisted-1/",
                    platform="instagram", thumbnail_url="https://cdn.example/persisted-reel.jpg",
                    like_count=15000, comment_count=500, published_at=datetime.now(timezone.utc),
                    source_metadata={"provider": self.provider_name, "media_product_type": "REELS",
                                     "discovery_method": "socialcrawl_public_video_search"},
                )
            ])
        async def fetch_video_metadata(self, video_url): return None
        async def validate_video(self, video_url): return True

    db = make_session()
    registry = get_registry()
    provider = ReelProvider({})
    registry.register_provider(provider.provider_name, provider)
    try:
        refreshed = asyncio.run(discover_live(None, 50, db, [provider.provider_name],
                                              force_refresh=True, prefer_database=True))
        assert refreshed["persistence"]["success"] is True
        assert refreshed["persistence"]["saved_count"] == 1
        assert any(v["original_url"].endswith("persisted-1/") for v in refreshed["videos"])

        # Simulate navigating away and back: a new normal request must load the
        # same record and its Reel metadata from PostgreSQL without calling providers.
        original = registry.get_active_providers
        registry.get_active_providers = lambda: (_ for _ in ()).throw(
            AssertionError("database feed should not call providers")
        )
        try:
            reopened = asyncio.run(discover_live(None, 50, db, prefer_database=True))
        finally:
            registry.get_active_providers = original
        reel = next(v for v in reopened["videos"] if v["original_url"].endswith("persisted-1/"))
        assert reel["source_metadata"]["media_product_type"] == "REELS"
    finally:
        registry.unregister_provider(provider.provider_name)
        db.close()


def test_persist_video_updates_existing_source_media_type_metadata():
    db = make_session()
    try:
        first = VideoInfo(title="Short", url="https://www.youtube.com/shorts/abc", platform="youtube",
                          source_metadata={"provider": "youtube", "media_type": "SHORTS"})
        row = persist_video(db, first)
        db.commit()
        updated = VideoInfo(title="Short", url="https://www.youtube.com/shorts/abc", platform="youtube",
                            source_metadata={"provider": "youtube", "media_type": "SHORTS", "is_short": True})
        persist_video(db, updated)
        db.commit()
        source = db.query(VideoSource).filter_by(video_id=row.id, provider_name="youtube").one()
        assert source.source_metadata["is_short"] is True
    finally:
        db.close()




def test_discovery_round_robin_keeps_facebook_and_instagram_when_early_provider_is_large():
    import asyncio
    from app.discovery.base.provider import VideoProvider
    from app.discovery.providers.registry import get_registry
    from app.services.discovery_service import discover_live

    class ListProvider(VideoProvider):
        def __init__(self, name, platform, urls):
            super().__init__({})
            self._name = name
            self._platform = platform
            self._urls = urls

        @property
        def provider_name(self): return self._name
        @property
        def display_name(self): return self._name
        async def discover_videos(self, query=None, limit=10):
            return ProviderResult(success=True, provider_name=self._name, videos=[
                VideoInfo(title=f"{self._name} {index}", url=url, platform=self._platform,
                    thumbnail_url="https://cdn.example/social-thumb.jpg",
                    published_at=datetime.now(timezone.utc), like_count=2500, comment_count=35,
                    source_metadata={"provider": self._name,
                                     "discovery_method": "socialcrawl_public_video_search",
                                     "content_type": "video"})
                for index, url in enumerate(self._urls)
            ])
        async def fetch_video_metadata(self, video_url): return None
        async def validate_video(self, video_url): return True

    db = make_session()
    registry = get_registry()
    providers = [
        ListProvider("high_volume", "youtube", [f"https://www.youtube.com/watch?v=bulk{i}" for i in range(30)]),
        ListProvider("socialcrawl_fb", "facebook", [
            "https://www.facebook.com/page/videos/viral-clip/123456/",
            "https://www.facebook.com/page/videos/funny-clip/789012/",
        ]),
        ListProvider("socialcrawl_ig", "instagram", [
            "https://www.instagram.com/reel/abc123/",
            "https://www.instagram.com/reel/def456/",
        ]),
    ]
    for provider in providers:
        registry.register_provider(provider.provider_name, provider)
    try:
        result = asyncio.run(discover_live(
            None, 10, db, [provider.provider_name for provider in providers],
            force_refresh=True, prefer_database=True,
        ))
        urls = {video["original_url"] for video in result["videos"]}
        assert "https://www.facebook.com/page/videos/viral-clip/123456/" in urls
        assert "https://www.instagram.com/reel/abc123/" in urls
        assert result["source_results"]["socialcrawl_fb"]["persisted_count"] == 2
        assert result["source_results"]["socialcrawl_ig"]["persisted_count"] == 2
    finally:
        for provider in providers:
            registry.unregister_provider(provider.provider_name)
        db.close()



def test_duplicate_youtube_discovery_merges_official_api_engagement_into_rss_primary():
    import asyncio
    from app.discovery.base.provider import VideoProvider
    from app.discovery.providers.registry import get_registry
    from app.services.discovery_service import discover_live

    class StaticProvider(VideoProvider):
        def __init__(self, name, item):
            super().__init__({})
            self._name = name
            self.item = item
        @property
        def provider_name(self): return self._name
        @property
        def display_name(self): return self._name
        async def discover_videos(self, query=None, limit=10):
            return ProviderResult(success=True, provider_name=self._name, videos=[self.item])
        async def fetch_video_metadata(self, video_url): return None
        async def validate_video(self, video_url): return True

    url = "https://www.youtube.com/watch?v=merged12345"
    now = datetime.now(timezone.utc)
    rss = StaticProvider("rss_feed", VideoInfo(
        title="RSS title", url=url, platform="youtube", thumbnail_url="https://cdn.example/youtube.jpg",
        published_at=now, source_metadata={"provider": "rss_feed"}))
    youtube = StaticProvider("youtube", VideoInfo(
        title="Official title", url=url, platform="youtube", published_at=now,
        view_count=100000, like_count=4500, comment_count=320,
        source_metadata={"provider": "youtube", "metrics_source": "youtube_data_api",
                         "like_count_source": "youtube_data_api", "comment_count_source": "youtube_data_api"}))
    db = make_session()
    registry = get_registry()
    for provider in (rss, youtube):
        registry.register_provider(provider.provider_name, provider)
    try:
        result = asyncio.run(discover_live(None, 10, db, ["rss_feed", "youtube"],
                                           force_refresh=True, prefer_database=True))
        assert result["count"] == 1
        video = result["videos"][0]
        assert video["verified_view_count"] == 100000
        assert video["verified_like_count"] == 4500
        assert video["verified_comment_count"] == 320
        assert set(video["source_metadata"]["source_providers"]) == {"rss_feed", "youtube"}
    finally:
        registry.unregister_provider("rss_feed")
        registry.unregister_provider("youtube")
        db.close()


def test_discovery_enriches_rss_youtube_results_using_registered_youtube_api_provider(monkeypatch):
    import asyncio
    from app.discovery.base.provider import VideoProvider
    from app.discovery.providers.registry import get_registry
    from app.discovery.providers.youtube_provider import YouTubeProvider
    from app.services.discovery_service import discover_live

    class RSSProvider(VideoProvider):
        @property
        def provider_name(self): return "rss_feed"
        @property
        def display_name(self): return "RSS"
        async def discover_videos(self, query=None, limit=10):
            return ProviderResult(success=True, provider_name=self.provider_name, videos=[
                VideoInfo(title="RSS video", url="https://www.youtube.com/watch?v=enrich12345",
                    platform="youtube", published_at=datetime.now(timezone.utc),
                    thumbnail_url="https://cdn.example/rss.jpg", source_metadata={"provider": "rss_feed"})
            ])
        async def fetch_video_metadata(self, video_url): return None
        async def validate_video(self, video_url): return True

    db = make_session()
    registry = get_registry()
    rss = RSSProvider({})
    youtube = YouTubeProvider({"api_key": "test-key"})
    async def fake_enrich(items):
        assert len(items) == 1
        items[0].like_count = 1234
        items[0].comment_count = 56
        items[0].source_metadata["metrics_source"] = "youtube_data_api"
        return 1
    monkeypatch.setattr(youtube, "enrich_external_youtube_videos", fake_enrich)
    registry.register_provider("rss_feed", rss)
    registry.register_provider("youtube", youtube)
    try:
        result = asyncio.run(discover_live(None, 10, db, ["rss_feed"], force_refresh=True))
        assert result["count"] == 1
        assert result["videos"][0]["verified_like_count"] == 1234
        assert result["videos"][0]["verified_comment_count"] == 56
    finally:
        registry.unregister_provider("rss_feed")
        registry.unregister_provider("youtube")
        db.close()

def test_facebook_hashtag_watch_landing_page_is_not_a_video():
    from app.services.discovery_service import _is_verified_video_candidate
    landing_page = VideoInfo(
        title="Viral reels videos", url="https://www.facebook.com/watch/hashtag/viralreels",
        platform="facebook", published_at=datetime.now(timezone.utc),
        source_metadata={"provider": "socialcrawl", "discovery_method": "socialcrawl_public_video_search"},
    )
    direct_reel = VideoInfo(
        title="Direct reel", url="https://www.facebook.com/reel/123456789",
        platform="facebook", published_at=datetime.now(timezone.utc),
        source_metadata={"provider": "socialcrawl", "discovery_method": "socialcrawl_public_video_search"},
    )
    assert _is_verified_video_candidate(landing_page) is False
    assert _is_verified_video_candidate(direct_reel) is True








def test_virality_assessment_requires_reported_views_or_high_engagement():
    from app.services.discovery_service import _virality_assessment
    assert _virality_assessment(100000, 100, 10)["virality_status"] == "viral_by_views"
    assert _virality_assessment(None, 10000, 20)["virality_status"] == "high_engagement"
    assert _virality_assessment(None, 2200, 35)["virality_status"] == "some_engagement"
    assert _virality_assessment(None, None, None)["virality_status"] == "insufficient_data"


def test_video_api_marks_viral_evidence_without_fabricating_missing_metrics():
    from app.services.discovery_service import video_to_api
    item = VideoInfo(
        title="Instagram Reel", url="https://www.instagram.com/reel/abc123/",
        platform="instagram", thumbnail_url="https://cdn.example/thumb.jpg",
        published_at=datetime.now(timezone.utc), like_count=2200, comment_count=35,
        source_metadata={"provider": "socialcrawl"},
    )
    payload = video_to_api(item)
    assert payload["verified_view_count"] is None
    assert payload["verified_like_count"] == 2200
    assert payload["verified_comment_count"] == 35
    assert payload["virality_status"] == "some_engagement"
    assert "not proof of virality" in payload["viral_score_basis"]





def test_database_trending_feed_filters_stale_facebook_hashtag_landing_pages():
    import asyncio
    from app.discovery.providers.registry import get_registry
    from app.services.discovery_service import discover_live

    db = make_session()
    valid = Video(
        title="Direct Facebook Reel",
        original_url="https://www.facebook.com/reel/123456789/",
        source_platform="facebook", status="partially_verified",
        verification_confidence=0.75, published_at=datetime.now(timezone.utc).replace(tzinfo=None),
        thumbnail_url="https://cdn.example/facebook-reel.jpg", verified_like_count=15000,
    )
    invalid = Video(
        title="#Viralreels in Video",
        original_url="https://www.facebook.com/watch/hashtag/viralreels",
        source_platform="facebook", status="partially_verified",
        verification_confidence=0.75, published_at=None,
    )
    db.add_all([valid, invalid])
    db.flush()
    for row in (valid, invalid):
        db.add(VideoSource(
            video_id=row.id, provider_name="socialcrawl", source_url=row.original_url,
            source_metadata={"provider": "socialcrawl", "discovery_method": "socialcrawl_public_video_search",
                             "public_page_metadata_fields": ["thumbnail_url", "published_at"],
                             "published_at_source": "public_page_time_element",
                             "published_at_precision": "exact"},
            is_primary=True,
        ))
    db.commit()

    registry = get_registry()
    original_providers = registry.get_active_providers
    registry.get_active_providers = lambda: (_ for _ in ()).throw(
        AssertionError("provider APIs must not be called for a database-backed feed")
    )
    try:
        result = asyncio.run(discover_live(None, 10, db, prefer_database=True))
        urls = [item["original_url"] for item in result["videos"]]
        assert "https://www.facebook.com/reel/123456789/" in urls
        assert "https://www.facebook.com/watch/hashtag/viralreels" not in urls
    finally:
        registry.get_active_providers = original_providers
        db.close()





def test_instagram_graph_api_combines_recent_and_top_reels_with_public_counters(monkeypatch):
    import asyncio
    from app.discovery.providers import instagram_provider as module
    from app.discovery.providers.instagram_provider import InstagramProvider

    class Response:
        def __init__(self, payload): self.payload = payload
        def raise_for_status(self): return None
        def json(self): return self.payload

    class Client:
        def __init__(self, *args, **kwargs): self.calls = []
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, params=None):
            self.calls.append(url)
            if url.endswith("/ig_hashtag_search"):
                return Response({"data": [{"id": "hashtag-1"}]})
            if url.endswith("/recent_media"):
                return Response({"data": [{
                    "id": "recent-1", "media_type": "VIDEO", "media_product_type": "REELS",
                    "permalink": "https://www.instagram.com/reel/recent1/", "caption": "Recent Reel",
                    "timestamp": "2026-12-08T10:00:00Z", "thumbnail_url": "https://cdn.example/recent.jpg",
                    "like_count": 2200, "comments_count": 35,
                }]})
            if url.endswith("/top_media"):
                return Response({"data": [{
                    "id": "top-1", "media_type": "VIDEO", "media_product_type": "REELS",
                    "permalink": "https://www.instagram.com/reel/top1/", "caption": "Top Reel",
                    "timestamp": "2026-12-07T10:00:00Z", "thumbnail_url": "https://cdn.example/top.jpg",
                    "like_count": 55000, "comments_count": 900,
                }]})
            raise AssertionError(f"Unexpected Instagram endpoint: {url}")

    monkeypatch.setattr(module.httpx, "AsyncClient", Client)
    provider = InstagramProvider({"access_token": "test-token", "user_id": "ig-user", "hashtags": ["viral"]})
    result = asyncio.run(provider.discover_videos(limit=10))
    assert result.success is True
    assert {item.url for item in result.videos} == {
        "https://www.instagram.com/reel/recent1/", "https://www.instagram.com/reel/top1/"
    }
    top = next(item for item in result.videos if item.url.endswith("top1/"))
    assert top.like_count == 55000
    assert top.comment_count == 900
    assert top.view_count is None
    assert top.source_metadata["discovery_edge"] == "top_media"




def test_balanced_feed_enforces_five_to_ten_reels_and_videos_per_platform():
    from app.services.discovery_service import _balance_video_payloads
    from datetime import timedelta

    payloads = []
    now = datetime.now(timezone.utc)
    for platform, host in (
        ("youtube", "youtube.com"),
        ("instagram", "instagram.com"),
        ("facebook", "facebook.com"),
    ):
        for index in range(12):
            if platform == "youtube":
                reel_url = f"https://www.youtube.com/shorts/{platform}-short-{index}"
                video_url = f"https://www.youtube.com/watch?v={platform}-video-{index}"
            elif platform == "instagram":
                reel_url = f"https://www.instagram.com/reel/{platform}-reel-{index}/"
                video_url = f"https://www.instagram.com/tv/{platform}-video-{index}/"
            else:
                reel_url = f"https://www.facebook.com/reel/{platform}-reel-{index}/"
                video_url = f"https://www.facebook.com/page/videos/{index}/"
            for url, kind in ((reel_url, "reels"), (video_url, "videos")):
                payloads.append({
                    "original_url": url,
                    "source_platform": platform,
                    "source_metadata": {"content_type": "short" if kind == "reels" and platform == "youtube" else None},
                    "published_at": (now - timedelta(minutes=index)).isoformat(),
                    "verified_view_count": 1000 + index,
                })

    selected, balance = _balance_video_payloads(payloads, 60)
    assert len(selected) == 60
    for platform in ("youtube", "instagram", "facebook"):
        assert balance[platform]["reels_selected"] == 10
        assert balance[platform]["videos_selected"] == 10
        assert balance[platform]["reels_target_met"] is True
        assert balance[platform]["videos_target_met"] is True


def test_balanced_feed_marks_minimum_as_best_effort_when_source_has_fewer_results():
    from app.services.discovery_service import _balance_video_payloads
    payloads = [
        {"original_url": f"https://www.instagram.com/reel/only-{i}/", "source_platform": "instagram",
         "source_metadata": {}, "published_at": None, "verified_view_count": None}
        for i in range(3)
    ]
    selected, balance = _balance_video_payloads(payloads, 60)
    assert len(selected) == 3
    assert balance["instagram"]["reels_available"] == 3
    assert balance["instagram"]["reels_selected"] == 3
    assert balance["instagram"]["reels_target_met"] is False
    assert balance["instagram"]["reels_supply_sufficient"] is False
    assert balance["instagram"]["videos_selected"] == 0
    assert set(("youtube", "facebook", "instagram")).issubset(balance)
    assert balance["facebook"]["reels_available"] == 0
    assert balance["youtube"]["videos_target_met"] is False


def test_database_feed_excludes_legacy_indexed_facebook_instagram_rows():
    from types import SimpleNamespace
    from app.services.discovery_service import _is_renderable_database_video

    legacy_source = SimpleNamespace(
        provider_name="facebook_indexed",
        source_metadata={"provider": "facebook_indexed", "discovery_method": "public_search_index"},
    )
    legacy_row = SimpleNamespace(
        original_url="https://www.facebook.com/reel/legacy123/", source_platform="facebook",
        thumbnail_url="https://cdn.example/legacy.jpg", published_at=datetime.now(timezone.utc),
        verified_view_count=1000, verified_like_count=None, verified_comment_count=None,
        sources=[legacy_source],
    )
    assert _is_renderable_database_video(legacy_row) is False

    current_source = SimpleNamespace(
        provider_name="socialcrawl",
        source_metadata={"provider": "socialcrawl", "discovery_method": "socialcrawl_public_video_search", "is_reel": True},
    )
    current_row = SimpleNamespace(
        original_url="https://www.facebook.com/reel/current123/", source_platform="facebook",
        thumbnail_url="https://cdn.example/current.jpg", published_at=datetime.now(timezone.utc),
        verified_view_count=1000, verified_like_count=None, verified_comment_count=None,
        sources=[current_source],
    )
    assert _is_renderable_database_video(current_row) is True
