import asyncio

from fastapi.responses import Response

from app.api.v1.endpoints.media import is_allowed_social_image_url, proxy_social_thumbnail


def test_social_cdn_allowlist_accepts_instagram_and_facebook_image_hosts():
    assert is_allowed_social_image_url("https://scontent.cdninstagram.com/v/t51/reel.jpg?sig=1")
    assert is_allowed_social_image_url("https://scontent.fbom16-1.fna.fbcdn.net/v/t15/video.jpg?sig=1")
    assert is_allowed_social_image_url("https://lookaside.fbsbx.com/image.jpg")


def test_social_cdn_allowlist_rejects_arbitrary_hosts_and_http():
    assert not is_allowed_social_image_url("https://evil.example/image.jpg")
    assert not is_allowed_social_image_url("http://scontent.cdninstagram.com/image.jpg")
    assert not is_allowed_social_image_url("https://cdninstagram.com.evil.example/image.jpg")
    assert not is_allowed_social_image_url("https://user:pass@scontent.cdninstagram.com/image.jpg")


def test_thumbnail_proxy_returns_image_bytes_with_safe_cache_headers(monkeypatch):
    class FakeUpstream:
        status_code = 200
        headers = {"content-type": "image/jpeg", "content-length": "4"}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def aiter_bytes(self):
            yield b"JPEG"

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        def stream(self, *_args, **_kwargs):
            return FakeUpstream()

    monkeypatch.setattr("app.api.v1.endpoints.media.httpx.AsyncClient", FakeClient)
    result = asyncio.run(proxy_social_thumbnail(
        "https://scontent.cdninstagram.com/v/t51/reel.jpg?sig=1"
    ))
    assert isinstance(result, Response)
    assert result.body == b"JPEG"
    assert result.media_type == "image/jpeg"
    assert result.headers["cache-control"].startswith("public, max-age=")
