"""Video discovery providers package.

This package contains provider implementations for discovering videos
from various sources on the internet.

Each provider implements the VideoProvider base class and follows
the normalization interface for returning VideoInfo objects.
"""

from app.discovery.base.provider import VideoProvider, ProviderResult, VideoInfo
from app.models.source_provider_models import (
    VideoInfo as VideoInfoModel,
    ProviderResult as ProviderResultModel,
    SocialMetrics,
)

# Import all provider implementations
from app.discovery.providers.search_engine import (
    SearchEngineProvider,
    BingSearchProvider,
    register_search_providers,
)
from app.discovery.providers.rss_feed import (
    RSSFeedProvider,
    YouTubeChannelRSSProvider,
    register_rss_providers,
)
from app.discovery.providers.media_news import (
    MediaNewsProvider,
    register_media_providers,
)
from app.discovery.providers.web_indexer import (
    WebVideoIndexerProvider,
    RedditVideoProvider,
    register_web_indexer,
    register_reddit_provider,
)
from app.discovery.providers.youtube_provider import (
    YouTubeProvider,
    register_youtube_provider,
)
from app.discovery.providers.reddit_provider import (
    RedditProvider,
    register_reddit_provider as register_reddit_api_provider,
)
from app.discovery.providers.instagram_provider import (
    InstagramProvider,
    register_instagram_provider,
)
from app.discovery.providers.instagram_indexed_search import (
    InstagramIndexedSearchProvider,
    register_instagram_indexed_search_provider,
)
from app.discovery.providers.facebook_provider import (
    FacebookProvider,
    register_facebook_provider,
)
from app.discovery.providers.facebook_indexed_search import (
    FacebookIndexedSearchProvider,
    register_facebook_indexed_search_provider,
)
from app.discovery.providers.additional_platforms import (
    DailymotionProvider, VimeoProvider, XProvider, PinterestProvider, LinkedInProvider,
    register_additional_platform_providers,
)

__all__ = [
    # Base classes
    "VideoProvider",
    "ProviderResult",
    "VideoInfo",
    "VideoInfoModel",
    "ProviderResultModel",
    "SocialMetrics",
    # Search providers
    "SearchEngineProvider",
    "BingSearchProvider",
    "register_search_providers",
    # RSS providers
    "RSSFeedProvider",
    "YouTubeChannelRSSProvider",
    "register_rss_providers",
    # Media/News providers
    "MediaNewsProvider",
    "register_media_providers",
    # Web indexer providers
    "WebVideoIndexerProvider",
    "RedditVideoProvider",
    "register_web_indexer",
    "register_reddit_provider",
    # Platform API providers (Phase 1: YouTube, Instagram, Facebook, Reddit)
    "YouTubeProvider",
    "register_youtube_provider",
    "InstagramProvider",
    "register_instagram_provider",
    "InstagramIndexedSearchProvider",
    "register_instagram_indexed_search_provider",
    "FacebookProvider",
    "register_facebook_provider",
    "FacebookIndexedSearchProvider",
    "register_facebook_indexed_search_provider",
    "RedditProvider",
    "register_reddit_api_provider",
    "DailymotionProvider", "VimeoProvider", "XProvider", "PinterestProvider", "LinkedInProvider",
    "register_additional_platform_providers",
]

# Provider registration function
def register_all_providers(registry, config: dict = None):
    """Register all available providers with the registry."""
    config = config or {}

    # Register search providers (DuckDuckGo always, Bing if API key)
    register_search_providers(registry, config)

    # Register RSS feed providers
    register_rss_providers(registry, config)

    # Register media/news providers
    register_media_providers(registry, config)

    # Register web indexer providers (Playwright-based)
    # Only register if Playwright is available
    try:
        import playwright
        register_web_indexer(registry, config)
        register_reddit_provider(registry, config)
    except ImportError:
        logger = __import__('logging').getLogger(__name__)
        logger.info("Playwright not available, skipping web indexer providers")

    # Always register platform providers so the UI can report missing credentials
    # and operators can see the required setup for each integration.
    register_youtube_provider(registry, config)
    register_reddit_api_provider(registry, config)
    register_instagram_provider(registry, config)
    register_facebook_provider(registry, config)
    # Global Facebook discovery uses public search-engine indexes and requires
    # no Page IDs or Meta token. Keep Graph API discovery separately available.
    register_facebook_indexed_search_provider(registry, config)
    # Global Instagram discovery uses public search-engine indexes and requires
    # no professional account or Meta token.
    register_instagram_indexed_search_provider(registry, config)
    register_additional_platform_providers(registry, config)

    logger = __import__('logging').getLogger(__name__)
    logger.info(f"Registered all providers: {list(registry.get_all_providers().keys())}")