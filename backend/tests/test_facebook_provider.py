"""Regression tests for third-party-only Facebook Page discovery."""

import asyncio
from app.discovery.providers.facebook_provider import FacebookProvider
from app.api.v1.endpoints import discovery as discovery_endpoint


def clear_facebook_env(monkeypatch):
    for key in (
        "FACEBOOK_ACCESS_TOKEN", "FACEBOOK_PAGE_ID", "FACEBOOK_OWN_PAGE_IDS",
        "FACEBOOK_PUBLIC_PAGE_IDS", "FACEBOOK_PAGE_IDS",
    ):
        monkeypatch.delenv(key, raising=False)


def test_token_without_public_targets_is_no_public_targets(monkeypatch):
    clear_facebook_env(monkeypatch)
    provider = FacebookProvider({"access_token": "test-token", "own_page_ids": ["123"]})
    result = asyncio.run(provider.discover_videos(limit=3))
    assert result.success is False
    assert provider.connection_state == "no_public_targets"
    assert provider.last_error_message


def test_missing_token_is_credentials_missing(monkeypatch):
    clear_facebook_env(monkeypatch)
    provider = FacebookProvider({"public_page_ids": ["456"]})
    result = asyncio.run(provider.discover_videos(limit=3))
    assert result.success is False
    assert provider.connection_state == "credentials_missing"


def test_own_pages_are_filtered_from_third_party_targets(monkeypatch):
    clear_facebook_env(monkeypatch)
    provider = FacebookProvider({
        "access_token": "test-token",
        "page_id": "111",
        "own_page_ids": ["111", "222"],
        "public_page_ids": ["111", "222", "333", "333"],
    })
    assert provider.page_ids == ["333"]
    assert provider.excluded_own_page_ids == ["111", "222"]
    assert provider.connection_state == "configured"


def test_status_reports_no_public_targets_not_missing_credentials(monkeypatch):
    clear_facebook_env(monkeypatch)
    provider = FacebookProvider({"access_token": "test-token", "own_page_ids": ["111"]})

    class Registry:
        def get_all_providers(self):
            return {"facebook": provider}

    monkeypatch.setattr(discovery_endpoint, "get_registry", lambda: Registry())
    status = asyncio.run(discovery_endpoint.provider_status())["facebook"]
    assert status["configured"] is False
    assert status["connection_state"] == "no_public_targets"
    assert status["required_configuration"] == "FACEBOOK_PUBLIC_PAGE_IDS (approved third-party Page IDs)"
    assert status["target_count"] == 0


def test_graph_permission_error_is_classified():
    provider = FacebookProvider({"access_token": "test-token", "public_page_ids": ["333"]})
    diagnostics = []
    provider._record_graph_error(
        {"code": 200, "type": "OAuthException", "message": "Permissions error"},
        diagnostics, "333", "/videos", "code=200",
    )
    assert provider.connection_state == "permission_error"
    assert provider.last_error_code == 200
    assert "Permissions error" in provider.last_error_message


def test_graph_expired_token_is_classified():
    provider = FacebookProvider({"access_token": "test-token", "public_page_ids": ["333"]})
    provider._record_graph_error(
        {"code": 190, "type": "OAuthException", "message": "Invalid OAuth access token"},
        [], "333", "/videos", "code=190",
    )
    assert provider.connection_state == "auth_error"


def test_graph_invalid_page_target_is_classified():
    provider = FacebookProvider({"access_token": "test-token", "public_page_ids": ["333"]})
    provider._record_graph_error(
        {"code": 803, "type": "GraphMethodException", "message": "Unknown page"},
        [], "333", "/videos", "code=803",
    )
    assert provider.connection_state == "target_error"


def test_discovery_uses_page_feed_for_video_attachments_only(monkeypatch):
    from app.discovery.providers import facebook_provider as fb_module

    calls = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "data": [{
                    "id": "333_999",
                    "message": "Public video post",
                    "created_time": "2026-11-30T12:00:00+0000",
                    "permalink_url": "https://www.facebook.com/page/posts/999",
                    "attachments": {"data": [{
                        "media_type": "video",
                        "type": "video_inline",
                        "target": {"url": "https://www.facebook.com/watch/?v=999"},
                        "media": {"image": {"src": "https://example.com/thumb.jpg"}},
                    }]},
                }]
            }

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params):
            calls.append(url)
            return Response()

    monkeypatch.setattr(fb_module.httpx, "AsyncClient", Client)
    provider = FacebookProvider({"access_token": "test-token", "public_page_ids": ["333"]})
    result = asyncio.run(provider.discover_videos(limit=5))

    assert result.success is True
    assert result.total_found == 1
    assert result.videos[0].platform == "facebook"
    assert "https://graph.facebook.com/" in calls[0]
    assert calls[0].endswith("/333/feed")
    assert not any(url.endswith("/333/videos") for url in calls)

























def test_facebook_graph_provider_maps_summary_like_and_comment_counts():
    provider = FacebookProvider({"access_token": "token", "public_page_ids": ["333"]})
    video = provider._parse_attachment(
        {
            "id": "333_123",
            "message": "Public Facebook video",
            "created_time": "2026-12-08T12:00:00+0000",
            "permalink_url": "https://www.facebook.com/watch/?v=123",
            "likes": {"summary": {"total_count": 1250}},
            "comments": {"summary": {"total_count": 87}},
        },
        {"media_type": "video", "target": {"url": "https://www.facebook.com/watch/?v=123"},
         "media": {"image": {"src": "https://cdn.example/fb.jpg"}}},
        "333",
    )
    assert video is not None
    assert video.like_count == 1250
    assert video.comment_count == 87
    assert video.view_count is None


def test_facebook_graph_provider_uses_filtered_like_reaction_summary_when_likes_edge_is_missing():
    provider = FacebookProvider({"access_token": "token", "public_page_ids": ["333"]})
    video = provider._parse_attachment(
        {"id": "333_124", "message": "Page Reel", "created_time": "2026-12-08T12:00:00+0000",
         "reactions": {"summary": {"total_count": 830}},
         "comments": {"summary": {"total_count": 44}}},
        {"media_type": "video", "target": {"url": "https://www.facebook.com/watch/?v=124"}},
        "333",
    )
    assert video is not None
    assert video.like_count == 830
    assert video.comment_count == 44


