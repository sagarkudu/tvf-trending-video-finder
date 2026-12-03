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
                    platform="youtube", view_count=100, source_metadata={"provider": self.provider_name})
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
    )
    db.add(row)
    db.flush()
    db.add(VideoSource(
        video_id=row.id,
        provider_name="instagram_indexed",
        source_url=row.original_url,
        source_metadata={"discovery_method": "public_search_index", "media_product_type": "REELS"},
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
                    platform="instagram", published_at=datetime(2022, 1, 1, tzinfo=timezone.utc),
                    source_metadata={"provider": self.provider_name, "media_product_type": "REELS",
                                     "discovery_method": "public_search_index"},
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
