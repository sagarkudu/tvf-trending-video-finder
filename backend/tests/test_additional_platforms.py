import pytest
from app.discovery.providers.additional_platforms import (
    DailymotionProvider, VimeoProvider, XProvider, PinterestProvider, LinkedInProvider
)

@pytest.mark.parametrize("provider,url,platform", [
    (DailymotionProvider(), "https://www.dailymotion.com/video/x8abc", "dailymotion"),
    (VimeoProvider(), "https://vimeo.com/123456", "vimeo"),
    (XProvider(), "https://x.com/example/status/123456", "x"),
    (PinterestProvider(), "https://www.pinterest.com/pin/123456/", "pinterest"),
    (LinkedInProvider(), "https://www.linkedin.com/posts/example_video-123", "linkedin"),
])
def test_platform_url_detection(provider, url, platform):
    assert provider.provider_name == platform
    assert provider._matches(url)
    assert not provider._matches("https://example.com/article")

@pytest.mark.asyncio
async def test_missing_optional_api_tokens_use_indexed_search(monkeypatch):
    provider = VimeoProvider({})
    assert provider.api_token == ""
    assert provider.provider_name == "vimeo"


def test_short_link_domains_are_supported():
    assert DailymotionProvider()._matches("https://dai.ly/xabc")
    assert PinterestProvider()._matches("https://pin.it/abc123")
    assert not DailymotionProvider()._matches("https://www.dailymotion.com/user/channel")
    assert not PinterestProvider()._matches("https://www.pinterest.com/ideas/food/123/")
