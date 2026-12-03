"""Search Engine Discovery Provider - Uses DuckDuckGo HTML for video discovery."""

import asyncio
import logging
import re
from typing import List, Optional, Dict, Any
from urllib.parse import quote_plus, urljoin, urlparse
from datetime import datetime

import httpx
from bs4 import BeautifulSoup

from app.discovery.base.provider import VideoProvider
from app.models.source_provider_models import VideoInfo, ProviderResult

logger = logging.getLogger(__name__)


class SearchEngineProvider(VideoProvider):
    """
    Discovers videos using search engine results (DuckDuckGo HTML).

    This provider scrapes DuckDuckGo's video search results page
    to find trending videos across multiple platforms.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.base_url = "https://html.duckduckgo.com/html/"
        self.timeout = config.get("timeout", 8) if config else 8
        self.request_timeout_seconds = 9
        self.max_results = config.get("max_results", 20) if config else 20
        self.search_queries = config.get("search_queries", [
            "trending viral videos",
            "popular videos this week",
            "most watched videos",
            "viral video clips",
            "trending now video"
        ]) if config else [
            "trending viral videos",
            "popular videos this week",
            "most watched videos",
            "viral video clips",
            "trending now video"
        ]

    @property
    def provider_name(self) -> str:
        return "search_engine"

    @property
    def display_name(self) -> str:
        return "Search Engine (DuckDuckGo)"

    async def discover_videos(
        self,
        query: Optional[str] = None,
        limit: int = 10
    ) -> ProviderResult:
        """Discover videos from DuckDuckGo video search."""
        videos = []
        search_query = query or "trending viral videos"

        try:
            # Search DuckDuckGo video results
            video_sites = "(site:youtube.com/watch OR site:youtu.be OR site:vimeo.com OR site:tiktok.com OR site:instagram.com/reel OR site:facebook.com/watch)"
            constrained_query = f"{search_query} {video_sites}"
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                response = await client.get(self.base_url, params={"q": constrained_query}, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.5",
                })

                if response.status_code != 200:
                    return ProviderResult(
                        success=False,
                        provider_name=self.provider_name,
                        error_message=f"Search failed with status {response.status_code}",
                    )

                soup = BeautifulSoup(response.text, 'html.parser')
                videos = self._parse_video_results(soup, limit)

        except Exception as e:
            logger.error(f"Search engine discovery failed: {e}")
            return ProviderResult(
                success=False,
                provider_name=self.provider_name,
                error_message=str(e),
            )

        return ProviderResult(
            success=True,
            provider_name=self.provider_name,
            videos=videos,
        )

    def _parse_video_results(self, soup: BeautifulSoup, limit: int) -> List[VideoInfo]:
        """Parse video results from DuckDuckGo HTML."""
        videos = []

        # DuckDuckGo video results are in .result__snippet or similar containers
        result_containers = soup.select('.result, .result--video, .video-tile, [data-type="video"], .tile--vid')

        # DuckDuckGo HTML results use .result with a.result__a as the destination.
        if not result_containers:
            result_containers = soup.select('a.result__a, a.result__url, a.tile__link')

        for container in result_containers[:limit]:
            try:
                video_info = self._extract_video_info(container)
                if video_info:
                    videos.append(video_info)
            except Exception as e:
                logger.debug(f"Failed to parse video container: {e}")
                continue

        return videos

    def _extract_video_info(self, container) -> Optional[VideoInfo]:
        """Extract video information from a result container."""
        # Try to find title
        title_elem = container.select_one('.result__title, .result__snippet, h3, .tile__title, [class*="title"]')
        if not title_elem:
            return None

        title = title_elem.get_text(strip=True)
        if not title or len(title) < 5:
            return None

        # Try to find URL
        link_elem = container.select_one('a.result__a[href], a[href]')
        if not link_elem:
            return None

        url = link_elem.get('href', '')
        if not url:
            return None

        # Make URL absolute
        if url.startswith('//'):
            url = 'https:' + url
        elif url.startswith('/'):
            url = urljoin(self.base_url, url)

        # Skip non-video URLs
        if not self._is_video_url(url):
            return None

        # Try to find thumbnail
        thumbnail = None
        img_elem = container.select_one('img')
        if img_elem:
            thumbnail = img_elem.get('src') or img_elem.get('data-src')
            if thumbnail and thumbnail.startswith('//'):
                thumbnail = 'https:' + thumbnail

        # Try to find description/snippet
        desc_elem = container.select_one('.result__snippet, .tile__description, [class*="snippet"]')
        description = desc_elem.get_text(strip=True) if desc_elem else None

        # Try to find channel/creator
        creator_elem = container.select_one('.result__source, .tile__channel, [class*="channel"], [class*="author"]')
        creator = creator_elem.get_text(strip=True) if creator_elem else None

        # Detect platform from URL
        platform = self._detect_platform(url)

        return VideoInfo(
            title=title,
            description=description,
            url=url,
            thumbnail_url=thumbnail,
            creator_name=creator,
            platform=platform,
            published_at=None,
            duration=None,
            view_count=None,
            tags=[],
            category=self._guess_category(title, description),
            source_metadata={
                "provider": self.provider_name,
                "discovery_method": "search_engine",
            }
        )

    def _is_video_url(self, url: str) -> bool:
        """Check if URL appears to be a video page."""
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        path = parsed.path.lower()
        if host in {"youtube.com", "m.youtube.com"}:
            return bool("v=" in parsed.query or re.match(r"^/(shorts|live|embed)/", path))
        if host == "youtu.be":
            return bool(path.strip("/"))
        if host in {"instagram.com", "instagr.am"}:
            return bool(re.match(r"^/(reel|reels|tv)/", path))
        if host in {"facebook.com", "m.facebook.com", "fb.watch"}:
            return bool(re.match(r"^/(watch|reel|reels)/", path) or re.search(r"/videos?/\\d+", path) or host == "fb.watch")
        if host == "tiktok.com" or host.endswith(".tiktok.com"):
            return bool(re.search(r"/video/\\d+", path))
        if host == "vimeo.com" or host.endswith(".vimeo.com"):
            return bool(re.match(r"^/\\d+", path))
        if host.endswith("dailymotion.com"):
            return bool(re.match(r"^/video/", path))
        return False

    def _detect_platform(self, url: str) -> str:
        """Detect platform from URL."""
        platform_map = {
            'youtube.com': 'youtube',
            'youtu.be': 'youtube',
            'vimeo.com': 'vimeo',
            'dailymotion.com': 'dailymotion',
            'twitch.tv': 'twitch',
            'tiktok.com': 'tiktok',
            'instagram.com': 'instagram',
            'facebook.com': 'facebook',
            'twitter.com': 'twitter',
            'x.com': 'twitter',
            'rumble.com': 'rumble',
            'odysee.com': 'odysee',
            'bitchute.com': 'bitchute',
            'brighteon.com': 'brighteon',
        }
        for domain, platform in platform_map.items():
            if domain in url.lower():
                return platform
        return 'unknown'

    def _guess_category(self, title: str, description: Optional[str]) -> str:
        """Guess category from title and description."""
        text = f"{title} {description or ''}".lower()

        categories = {
            'technology': ['tech', 'software', 'app', 'ai', 'machine learning', 'programming', 'developer', 'gadget', 'robot', 'quantum'],
            'gaming': ['game', 'gamer', 'playstation', 'xbox', 'nintendo', 'stream', 'esports', 'gaming'],
            'entertainment': ['movie', 'tv', 'actor', 'celebrity', 'comedy', 'funny', 'trailer'],
            'education': ['learn', 'tutorial', 'course', 'how to', 'education', 'study', 'student', 'lecture'],
            'science': ['science', 'research', 'experiment', 'physics', 'biology', 'chemistry', 'space', 'nasa'],
            'travel': ['travel', 'tourism', 'vacation', 'beach', 'mountain', 'city', 'trip'],
            'food': ['food', 'cooking', 'recipe', 'restaurant', 'chef', 'meal', 'tasty'],
            'finance': ['money', 'finance', 'investment', 'stocks', 'crypto', 'business', 'economy'],
            'comedy': ['funny', 'humor', 'joke', 'comedy', 'laugh', 'hilarious', 'meme'],
            'news': ['news', 'breaking', 'politics', 'world', 'current events'],
            'health_fitness': ['health', 'fitness', 'workout', 'exercise', 'medical', 'doctor', 'wellness'],
            'music': ['music', 'song', 'album', 'artist', 'concert', 'band', 'singer'],
            'sports': ['sport', 'football', 'basketball', 'soccer', 'tennis', 'olympics', 'nba', 'nfl'],
        }

        for category, keywords in categories.items():
            if any(kw in text for kw in keywords):
                return category
        return 'other'

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        """Fetch detailed metadata for a video URL."""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(video_url, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                })

                if response.status_code != 200:
                    return None

                soup = BeautifulSoup(response.text, 'html.parser')

                # Try to extract Open Graph metadata
                title = self._get_meta(soup, 'og:title') or self._get_meta(soup, 'twitter:title')
                description = self._get_meta(soup, 'og:description') or self._get_meta(soup, 'twitter:description')
                thumbnail = self._get_meta(soup, 'og:image') or self._get_meta(soup, 'twitter:image')
                creator = self._get_meta(soup, 'og:site_name') or self._get_meta(soup, 'author')
                duration = self._get_meta(soup, 'og:video:duration')
                published = self._get_meta(soup, 'og:video:release_date') or self._get_meta(soup, 'article:published_time')

                return VideoInfo(
                    title=title or "Unknown",
                    description=description,
                    url=video_url,
                    thumbnail_url=thumbnail,
                    creator_name=creator,
                    platform=self._detect_platform(video_url),
                    published_at=self._parse_date(published) if published else None,
                    duration=int(duration) if duration and duration.isdigit() else None,
                    view_count=None,
                    tags=[],
                    category=self._guess_category(title or "", description),
                    source_metadata={"provider": self.provider_name},
                )
        except Exception as e:
            logger.error(f"Failed to fetch metadata for {video_url}: {e}")
            return None

    def _get_meta(self, soup: BeautifulSoup, property_name: str) -> Optional[str]:
        """Get meta tag content by property or name."""
        # Try property first (Open Graph)
        tag = soup.find('meta', property=property_name)
        if tag:
            return tag.get('content')
        # Try name (Twitter Card, etc.)
        tag = soup.find('meta', attrs={'name': property_name})
        if tag:
            return tag.get('content')
        return None

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Parse date string to datetime."""
        formats = [
            '%Y-%m-%dT%H:%M:%S%z',
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%d',
            '%B %d, %Y',
            '%b %d, %Y',
        ]
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        return None

    async def validate_video(self, video_url: str) -> bool:
        """Validate video URL accessibility."""
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.head(video_url, follow_redirects=True)
                return response.status_code == 200
        except Exception:
            return False

    async def fetch_engagement_metrics(self, video_url: str) -> Optional[Dict[str, int]]:
        """Fetch engagement metrics (basic implementation)."""
        # For search engine, we don't have direct access to metrics
        # This would require platform-specific API calls
        return None


class BingSearchProvider(VideoProvider):
    """Bing Video Search API Provider (requires API key)."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.api_key = config.get("bing_api_key") if config else None
        self.base_url = "https://api.bing.microsoft.com/v7.0/videos/search"
        self.timeout = config.get("timeout", 8) if config else 8
        self.request_timeout_seconds = 9

    @property
    def provider_name(self) -> str:
        return "bing_search"

    @property
    def display_name(self) -> str:
        return "Bing Video Search API"

    async def discover_videos(
        self,
        query: Optional[str] = None,
        limit: int = 10
    ) -> ProviderResult:
        if not self.api_key:
            return ProviderResult(
                success=False,
                provider_name=self.provider_name,
                error_message="Bing API key not configured",
            )

        search_query = query or "trending viral videos"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    self.base_url,
                    params={"q": search_query, "count": min(limit, 50)},
                    headers={"Ocp-Apim-Subscription-Key": self.api_key},
                )

                if response.status_code != 200:
                    return ProviderResult(
                        success=False,
                        provider_name=self.provider_name,
                        error_message=f"Bing API error: {response.status_code}",
                    )

                data = response.json()
                videos = []

                for item in data.get("value", [])[:limit]:
                    videos.append(VideoInfo(
                        title=item.get("name", ""),
                        description=item.get("description"),
                        url=item.get("contentUrl", ""),
                        thumbnail_url=item.get("thumbnailUrl"),
                        creator_name=item.get("publisher", [{}])[0].get("name") if item.get("publisher") else None,
                        platform=self._detect_platform(item.get("contentUrl", "")),
                        published_at=self._parse_date(item.get("datePublished")) if item.get("datePublished") else None,
                        duration=item.get("duration"),
                        view_count=item.get("viewCount"),
                        tags=item.get("tags", []),
                        category=self._guess_category(item.get("name", ""), item.get("description")),
                        source_metadata={
                            "provider": self.provider_name,
                            "bing_id": item.get("videoId"),
                        }
                    ))

                return ProviderResult(
                    success=True,
                    provider_name=self.provider_name,
                    videos=videos,
                )
        except Exception as e:
            logger.error(f"Bing search discovery failed: {e}")
            return ProviderResult(
                success=False,
                provider_name=self.provider_name,
                error_message=str(e),
            )

    def _detect_platform(self, url: str) -> str:
        platform_map = {
            'youtube.com': 'youtube', 'youtu.be': 'youtube',
            'vimeo.com': 'vimeo', 'dailymotion.com': 'dailymotion',
            'twitch.tv': 'twitch', 'tiktok.com': 'tiktok',
            'instagram.com': 'instagram', 'facebook.com': 'facebook',
            'twitter.com': 'twitter', 'x.com': 'twitter',
        }
        for domain, platform in platform_map.items():
            if domain in url.lower():
                return platform
        return 'unknown'

    def _guess_category(self, title: str, description: Optional[str]) -> str:
        text = f"{title} {description or ''}".lower()
        categories = {
            'technology': ['tech', 'software', 'app', 'ai', 'machine learning'],
            'gaming': ['game', 'gamer', 'playstation', 'xbox', 'nintendo'],
            'entertainment': ['movie', 'tv', 'actor', 'celebrity', 'comedy'],
            'education': ['learn', 'tutorial', 'course', 'how to'],
            'science': ['science', 'research', 'experiment', 'physics', 'space'],
            'travel': ['travel', 'tourism', 'vacation', 'beach'],
            'food': ['food', 'cooking', 'recipe', 'restaurant'],
            'finance': ['money', 'finance', 'investment', 'stocks', 'crypto'],
            'comedy': ['funny', 'humor', 'joke', 'comedy', 'laugh'],
            'news': ['news', 'breaking', 'politics', 'world'],
        }
        for category, keywords in categories.items():
            if any(kw in text for kw in keywords):
                return category
        return 'other'

    def _parse_date(self, date_str: str):
        from datetime import datetime
        try:
            return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        except Exception:
            return None

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        return None

    async def validate_video(self, video_url: str) -> bool:
        return True

    async def fetch_engagement_metrics(self, video_url: str) -> Optional[Dict[str, int]]:
        return None


# Registration function for easy integration
def register_search_providers(registry, config: Optional[Dict[str, Any]] = None):
    """Register search engine providers with the registry."""
    config = config or {}

    # Register DuckDuckGo (no API key needed)
    ddg_provider = SearchEngineProvider(config.get("search_engine", {}))
    registry.register_provider("search_engine", ddg_provider)

    # Register Bing if API key available
    bing_config = config.get("bing_search", {})
    if bing_config.get("api_key"):
        bing_provider = BingSearchProvider(bing_config)
        registry.register_provider("bing_search", bing_provider)

    logger.info("Search engine providers registered")