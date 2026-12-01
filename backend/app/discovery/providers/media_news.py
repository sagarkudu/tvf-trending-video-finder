"""Media/News Video Discovery Provider - Discovers videos from news and media websites."""

import asyncio
import logging
import re
from typing import List, Optional, Dict, Any
from datetime import datetime
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from app.discovery.base.provider import VideoProvider
from app.models.source_provider_models import VideoInfo, ProviderResult

logger = logging.getLogger(__name__)


class MediaNewsProvider(VideoProvider):
    """
    Discovers videos from news and media websites.

    Sources include:
    - Major news outlets (CNN, BBC, Reuters, etc.)
    - Tech news sites (The Verge, Engadget, TechCrunch, Ars Technica)
    - Science/educational sites (NASA, TED, etc.)
    - Entertainment sites (Variety, Hollywood Reporter)
    """

    DEFAULT_SOURCES = {
        "cnn_video": {
            "url": "https://www.cnn.com/video",
            "selectors": {
                "container": ".cd__content, .card",
                "title": ".cd__headline, .card__title, h3",
                "link": "a[href*='/videos/']",
                "thumbnail": "img[data-src], img[src]",
                "description": ".cd__description, .card__text",
            },
            "base_url": "https://www.cnn.com",
        },
        "bbc_video": {
            "url": "https://www.bbc.com/news/video",
            "selectors": {
                "container": ".gel-layout__item, .media__content",
                "title": ".media__title, h3",
                "link": "a[href*='/video/']",
                "thumbnail": "img[data-src], img[src]",
                "description": ".media__summary, .media__description",
            },
            "base_url": "https://www.bbc.com",
        },
        "reuters_video": {
            "url": "https://www.reuters.com/video/",
            "selectors": {
                "container": ".video-card, .story-card",
                "title": ".video-card__title, .story-card__title, h3",
                "link": "a[href*='/video/']",
                "thumbnail": "img[data-src], img[src]",
                "description": ".video-card__description, .story-card__description",
            },
            "base_url": "https://www.reuters.com",
        },
        "the_verge": {
            "url": "https://www.theverge.com/video",
            "selectors": {
                "container": ".c-entry-box--compact, .c-compact-river__entry",
                "title": ".c-entry-box--compact__title, h2, h3",
                "link": "a[href]",
                "thumbnail": ".c-entry-box--compact__image img, img",
                "description": ".c-entry-box--compact__description",
            },
            "base_url": "https://www.theverge.com",
        },
        "engadget": {
            "url": "https://www.engadget.com/video/",
            "selectors": {
                "container": ".o-hit__content, .js-stream-content",
                "title": ".o-hit__title, h3, h2",
                "link": "a[href]",
                "thumbnail": ".o-hit__media img, img",
                "description": ".o-hit__description",
            },
            "base_url": "https://www.engadget.com",
        },
        "techcrunch": {
            "url": "https://techcrunch.com/video/",
            "selectors": {
                "container": ".post-block, .river-block",
                "title": ".post-block__title, .river-block__title, h2",
                "link": "a[href]",
                "thumbnail": ".post-block__media img, img",
                "description": ".post-block__content, .river-block__content",
            },
            "base_url": "https://techcrunch.com",
        },
        "ars_technica": {
            "url": "https://arstechnica.com/video/",
            "selectors": {
                "container": ".article, .listing-item",
                "title": ".article-title, .listing-title, h2, h3",
                "link": "a[href]",
                "thumbnail": ".article-image img, img",
                "description": ".article-excerpt, .listing-excerpt",
            },
            "base_url": "https://arstechnica.com",
        },
        "ted_talks": {
            "url": "https://www.ted.com/talks",
            "selectors": {
                "container": ".talk-link, .media__message",
                "title": ".talk-link__speaker, h3, h4",
                "link": "a[href*='/talks/']",
                "thumbnail": "img[src*='tedcdn'], .talk-link__image img",
                "description": ".talk-link__description",
            },
            "base_url": "https://www.ted.com",
        },
        "nasa_video": {
            "url": "https://www.nasa.gov/multimedia/video/",
            "selectors": {
                "container": ".video-item, .media-item",
                "title": "h3, h4, .title",
                "link": "a[href]",
                "thumbnail": "img[src], .media-thumbnail img",
                "description": ".description, .excerpt",
            },
            "base_url": "https://www.nasa.gov",
        },
    }

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.sources = config.get("sources", self.DEFAULT_SOURCES) if config else self.DEFAULT_SOURCES
        self.timeout = config.get("timeout", 30) if config else 30
        self.max_per_source = config.get("max_per_source", 10) if config else 10

    @property
    def provider_name(self) -> str:
        return "media_news"

    @property
    def display_name(self) -> str:
        return "Media & News Video"

    async def discover_videos(
        self,
        query: Optional[str] = None,
        limit: int = 10
    ) -> ProviderResult:
        """Discover videos from media/news sources."""
        all_videos = []

        # Filter sources by query if provided
        sources_to_check = list(self.sources.items())
        if query:
            sources_to_check = [
                (name, config) for name, config in sources_to_check
                if query.lower() in name.lower()
            ]

        # Fetch from multiple sources in parallel
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            tasks = [
                self._fetch_source(client, name, config, min(self.max_per_source, limit))
                for name, config in sources_to_check
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Media source fetch error: {result}")
                    continue
                if result:
                    all_videos.extend(result)

        # Deduplicate and limit
        unique_videos = self._deduplicate_videos(all_videos)
        limited_videos = unique_videos[:limit]

        return ProviderResult(
            success=True,
            provider_name=self.provider_name,
            videos=limited_videos,
        )

    async def _fetch_source(
        self,
        client: httpx.AsyncClient,
        source_name: str,
        config: Dict[str, Any],
        max_items: int
    ) -> List[VideoInfo]:
        """Fetch videos from a single media source."""
        try:
            url = config["url"]
            selectors = config["selectors"]
            base_url = config.get("base_url", "")

            response = await client.get(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
            })

            if response.status_code != 200:
                logger.warning(f"Source {source_name} returned status {response.status_code}")
                return []

            soup = BeautifulSoup(response.text, 'html.parser')
            videos = []

            containers = soup.select(selectors["container"])
            for container in containers[:max_items]:
                try:
                    video = self._parse_container(container, selectors, base_url, source_name)
                    if video:
                        videos.append(video)
                except Exception as e:
                    logger.debug(f"Failed to parse container from {source_name}: {e}")
                    continue

            logger.info(f"Fetched {len(videos)} videos from {source_name}")
            return videos

        except Exception as e:
            logger.error(f"Failed to fetch from {source_name}: {e}")
            return []

    def _parse_container(
        self,
        container,
        selectors: Dict[str, str],
        base_url: str,
        source_name: str
    ) -> Optional[VideoInfo]:
        """Parse a video container element."""
        # Get title
        title_elem = container.select_one(selectors["title"])
        if not title_elem:
            return None

        title = title_elem.get_text(strip=True)
        if not title or len(title) < 5:
            return None

        # Get link
        link_elem = container.select_one(selectors["link"])
        if not link_elem:
            # Try any link in container
            link_elem = container.select_one("a[href]")

        if not link_elem:
            return None

        url = link_elem.get('href', '')
        if not url:
            return None

        # Make absolute
        if url.startswith('//'):
            url = 'https:' + url
        elif url.startswith('/'):
            url = urljoin(base_url, url)

        # Verify it's a video URL
        if not self._is_video_url(url, source_name):
            return None

        # Get thumbnail
        thumbnail = None
        thumb_elem = container.select_one(selectors["thumbnail"])
        if thumb_elem:
            thumbnail = thumb_elem.get('data-src') or thumb_elem.get('src') or thumb_elem.get('data-lazy-src')
            if thumbnail and thumbnail.startswith('//'):
                thumbnail = 'https:' + thumbnail

        # Get description
        description = None
        if "description" in selectors:
            desc_elem = container.select_one(selectors["description"])
            if desc_elem:
                description = desc_elem.get_text(strip=True)[:500]

        # Get creator/publisher
        creator = source_name.replace('_', ' ').title()

        return VideoInfo(
            title=title,
            description=description,
            url=url,
            thumbnail_url=thumbnail,
            creator_name=creator,
            platform=self._detect_platform(source_name, url),
            published_at=None,  # Would need individual page fetch
            duration=None,
            view_count=None,
            tags=[],
            category=self._guess_category(title, description),
            source_metadata={
                "provider": self.provider_name,
                "source_name": source_name,
                "source_url": config["url"],
            }
        )

    def _is_video_url(self, url: str, source_name: str) -> bool:
        """Check if URL is likely a video page."""
        video_patterns = [
            '/video/', '/videos/', '/watch/', '/embed/',
            '/player/', '/clip/', '/talks/',
        ]

        # Check URL patterns
        for pattern in video_patterns:
            if pattern in url.lower():
                return True

        # Source-specific checks
        if source_name in ['ted_talks'] and '/talks/' in url:
            return True
        if source_name in ['youtube'] and ('watch?v=' in url or 'youtu.be' in url):
            return True

        return False

    def _detect_platform(self, source_name: str, url: str) -> str:
        """Detect platform from source name or URL."""
        platform_map = {
            'cnn_video': 'cnn',
            'bbc_video': 'bbc',
            'reuters_video': 'reuters',
            'the_verge': 'theverge',
            'engadget': 'engadget',
            'techcrunch': 'techcrunch',
            'ars_technica': 'ars_technica',
            'ted_talks': 'ted',
            'nasa_video': 'nasa',
        }
        return platform_map.get(source_name, source_name)

    def _guess_category(self, title: str, description: Optional[str]) -> str:
        """Guess category from title and description."""
        text = f"{title} {description or ''}".lower()

        categories = {
            'technology': ['tech', 'software', 'app', 'ai', 'machine learning', 'programming', 'developer', 'gadget', 'robot', 'quantum', 'cyber', 'startup', 'innovation'],
            'gaming': ['game', 'gamer', 'playstation', 'xbox', 'nintendo', 'stream', 'esports', 'gaming', 'twitch', 'steam', 'console'],
            'entertainment': ['movie', 'tv', 'actor', 'celebrity', 'comedy', 'funny', 'trailer', 'netflix', 'film', 'hollywood', 'streaming', 'series'],
            'education': ['learn', 'tutorial', 'course', 'how to', 'education', 'study', 'student', 'lecture', 'lesson', 'explained'],
            'science': ['science', 'research', 'experiment', 'physics', 'biology', 'chemistry', 'space', 'nasa', 'discovery', 'climate', 'environment'],
            'travel': ['travel', 'tourism', 'vacation', 'beach', 'mountain', 'city', 'trip', 'adventure', 'explore'],
            'food': ['food', 'cooking', 'recipe', 'restaurant', 'chef', 'meal', 'tasty', 'kitchen', 'cuisine'],
            'finance': ['money', 'finance', 'investment', 'stocks', 'crypto', 'business', 'economy', 'market', 'trading', 'banking'],
            'comedy': ['funny', 'humor', 'joke', 'comedy', 'laugh', 'hilarious', 'meme', 'standup', 'sketch'],
            'news': ['news', 'breaking', 'politics', 'world', 'current events', 'report', 'headline', 'investigation', 'analysis'],
            'health_fitness': ['health', 'fitness', 'workout', 'exercise', 'medical', 'doctor', 'wellness', 'yoga', 'mental health', 'nutrition'],
            'music': ['music', 'song', 'album', 'artist', 'concert', 'band', 'singer', 'performance', 'festival', 'tour'],
            'sports': ['sport', 'football', 'basketball', 'soccer', 'tennis', 'olympics', 'nba', 'nfl', 'match', 'championship', 'league'],
        }

        for category, keywords in categories.items():
            if any(kw in text for kw in keywords):
                return category
        return 'other'

    def _deduplicate_videos(self, videos: List[VideoInfo]) -> List[VideoInfo]:
        """Remove duplicate videos based on URL."""
        seen = set()
        unique = []
        for video in videos:
            normalized = video.url.lower().rstrip('/')
            if normalized not in seen:
                seen.add(normalized)
                unique.append(video)
        return unique

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        """Fetch detailed metadata from a video page."""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(video_url, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                })

                if response.status_code != 200:
                    return None

                soup = BeautifulSoup(response.text, 'html.parser')

                # Try Open Graph tags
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
                    platform=self._detect_platform_from_url(video_url),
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
        tag = soup.find('meta', property=property_name)
        if tag:
            return tag.get('content')
        tag = soup.find('meta', attrs={'name': property_name})
        if tag:
            return tag.get('content')
        return None

    def _detect_platform_from_url(self, url: str) -> str:
        platform_map = {
            'youtube.com': 'youtube', 'youtu.be': 'youtube',
            'vimeo.com': 'vimeo', 'dailymotion.com': 'dailymotion',
            'cnn.com': 'cnn', 'bbc.com': 'bbc', 'reuters.com': 'reuters',
            'theverge.com': 'theverge', 'engadget.com': 'engadget',
            'techcrunch.com': 'techcrunch', 'arstechnica.com': 'ars_technica',
            'ted.com': 'ted', 'nasa.gov': 'nasa',
        }
        for domain, platform in platform_map.items():
            if domain in url.lower():
                return platform
        return 'unknown'

    def _parse_date(self, date_str: str):
        from datetime import datetime
        formats = [
            '%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%d', '%B %d, %Y', '%b %d, %Y',
        ]
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        return None

    async def validate_video(self, video_url: str) -> bool:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.head(video_url, follow_redirects=True)
                return response.status_code == 200
        except Exception:
            return False

    async def fetch_engagement_metrics(self, video_url: str) -> Optional[Dict[str, int]]:
        return None


# Registration function
def register_media_providers(registry, config: Optional[Dict[str, Any]] = None):
    """Register media/news providers with the registry."""
    config = config or {}
    provider = MediaNewsProvider(config.get("media_news", {}))
    registry.register_provider("media_news", provider)
    logger.info("Media/News providers registered")