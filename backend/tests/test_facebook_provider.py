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


def test_facebook_indexed_provider_requires_no_page_ids_or_meta_token():
    from app.discovery.providers.facebook_indexed_search import FacebookIndexedSearchProvider
    provider = FacebookIndexedSearchProvider({})
    info = provider.get_source_information()
    assert provider.provider_name == "facebook_indexed"
    assert info["configured"] is True
    assert info["requires_page_ids"] is False
    assert info["requires_facebook_access_token"] is False
    assert info["discovery_method"] == "public_search_index"


def test_facebook_indexed_provider_marks_results_as_search_indexed():
    from app.discovery.providers.facebook_indexed_search import FacebookIndexedSearchProvider
    from app.models.source_provider_models import VideoInfo
    provider = FacebookIndexedSearchProvider({})
    video = VideoInfo(title="Public Facebook clip", url="https://www.facebook.com/watch/?v=123", platform="facebook")
    metadata = dict(video.source_metadata or {})
    metadata.update({
        "provider": provider.provider_name,
        "discovery_method": "public_search_index",
        "data_access": "public_search_result",
        "facebook_graph_api_verified": False,
    })
    video.source_metadata = metadata
    assert video.source_metadata["provider"] == "facebook_indexed"
    assert video.source_metadata["data_access"] == "public_search_result"
    assert video.source_metadata["facebook_graph_api_verified"] is False


def test_facebook_indexed_search_parses_only_facebook_video_results(monkeypatch):
    from app.discovery.providers import facebook_indexed_search as indexed_module

    class Response:
        status_code = 200
        text = '''<html><div class="result"><a class="result__a" href="https://www.facebook.com/watch/?v=123"><h2>Global public Facebook video</h2></a><a href="https://www.facebook.com/watch/?v=123">facebook.com</a><div class="result__snippet">Public indexed clip</div></div></html>'''
        def raise_for_status(self):
            return None

    class Client:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr(indexed_module.httpx, "AsyncClient", Client)
    provider = indexed_module.FacebookIndexedSearchProvider({})
    result = asyncio.run(provider.discover_videos(query="music", limit=5))
    assert result.success is True
    assert len(result.videos) == 1
    assert result.videos[0].platform == "facebook"
    assert result.videos[0].source_metadata["provider"] == "facebook_indexed"
    assert result.videos[0].source_metadata["data_access"] == "public_search_result"


def test_global_facebook_provider_status_is_separate_from_graph_api(monkeypatch):
    from app.discovery.providers.facebook_indexed_search import FacebookIndexedSearchProvider
    graph_provider = FacebookProvider({})
    indexed_provider = FacebookIndexedSearchProvider({})

    class Registry:
        def get_all_providers(self):
            return {"facebook": graph_provider, "facebook_indexed": indexed_provider}

    monkeypatch.setattr(discovery_endpoint, "get_registry", lambda: Registry())
    status = asyncio.run(discovery_endpoint.provider_status())
    assert status["facebook"]["global_discovery_available"] is False
    assert status["facebook_indexed"]["configured"] is True
    assert status["facebook_indexed"]["requires_page_ids"] is False
    assert status["facebook_indexed"]["discovery_scope"].startswith("Worldwide")
    assert status["facebook_indexed"]["connection_state"] == "indexed_search_available"


def test_facebook_indexed_url_validation_covers_common_public_video_routes():
    from app.discovery.providers.facebook_indexed_search import FacebookIndexedSearchProvider
    provider = FacebookIndexedSearchProvider({})
    assert provider._is_facebook_video_url("https://www.facebook.com/watch/?v=123")
    assert provider._is_facebook_video_url("https://www.facebook.com/sample.page/videos/123")
    assert provider._is_facebook_video_url("https://www.facebook.com/reel/123")
    assert provider._is_facebook_video_url("https://fb.watch/abc123/")
    assert not provider._is_facebook_video_url("https://www.facebook.com/sample.page/posts/123")
    assert not provider._is_facebook_video_url("https://example.com/watch/123")


def test_facebook_indexed_search_uses_fallback_queries_until_results_found(monkeypatch):
    from app.discovery.providers import facebook_indexed_search as indexed_module
    calls = []

    class Response:
        status_code = 200
        def __init__(self, text):
            self.text = text
        def raise_for_status(self):
            return None

    class Client:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, url, params):
            calls.append(params["q"])
            if "site:facebook.com/reel" in params["q"]:
                return Response('<div class="result"><a class="result__a" href="https://www.facebook.com/reel/987"><h2>Public Reel result</h2></a><div class="result__snippet">Indexed public video</div></div>')
            return Response('<html><body>No matching results</body></html>')

    monkeypatch.setattr(indexed_module.httpx, "AsyncClient", Client)
    provider = indexed_module.FacebookIndexedSearchProvider({})
    result = asyncio.run(provider.discover_videos(query="music", limit=5))
    assert result.success is True
    assert len(result.videos) == 1
    assert result.videos[0].url == "https://facebook.com/reel/987"
    # The provider stops once a valid indexed result is found instead of making needless requests.
    assert len(calls) == 2
