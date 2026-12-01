"""RSS/Feed Discovery Provider - Discovers videos from RSS/Atom feeds."""

import asyncio
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from urllib.parse import urljoin

import httpx
try:
    import feedparser
except ImportError:  # lightweight XML fallback keeps RSS discovery usable without feedparser
    feedparser = None
import xml.etree.ElementTree as ET

from app.discovery.base.provider import VideoProvider
from app.models.source_provider_models import VideoInfo, ProviderResult

logger = logging.getLogger(__name__)


def _parse_rss_entries(xml_text: str) -> List[Dict[str, Any]]:
    """Parse RSS/Atom using feedparser when installed, otherwise stdlib XML."""
    if feedparser is not None:
        parsed = feedparser.parse(xml_text)
        return [dict(entry) for entry in parsed.entries]
    root = ET.fromstring(xml_text)
    entries = []
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] not in {"item", "entry"}:
            continue
        data: Dict[str, Any] = {}
        links = []
        for child in list(element):
            key = child.tag.rsplit("}", 1)[-1]
            value = (child.text or "").strip()
            if key == "link":
                href = child.attrib.get("href") or value
                if href:
                    links.append({"href": href})
                    data.setdefault("link", href)
            elif key in {"videoId", "videoid"}:
                data["yt_videoid"] = value
            elif key in {"description", "summary", "content"}:
                data.setdefault("summary", value)
                data.setdefault("description", value)
            elif value:
                data[key] = value
        if links:
            data["links"] = links
        entries.append(data)
    return entries


class RSSFeedProvider(VideoProvider):
    """
    Discovers videos from RSS/Atom feeds.

    Supports:
    - YouTube channel RSS feeds
    - Vimeo RSS feeds
    - Dailymotion RSS feeds
    - Generic video podcast feeds
    - News site video feeds
    """

    DEFAULT_FEEDS = {
        "youtube_trending": "https://www.youtube.com/feeds/videos.xml?chart=mostPopular",
        "youtube_gaming": "https://www.youtube.com/feeds/videos.xml?chart=mostPopular&region_code=US&category=20",
        "youtube_music": "https://www.youtube.com/feeds/videos.xml?chart=mostPopular&region_code=US&category=10",
        "youtube_tech": "https://www.youtube.com/feeds/videos.xml?chart=mostPopular&region_code=US&category=28",
        "vimeo_staff_picks": "https://vimeo.com/channels/staffpicks/rss",
        "vimeo_ondemand": "https://vimeo.com/ondemand/rss",
        "dailymotion_trending": "https://www.dailymotion.com/rss/relevance/search/trending",
        "ted_talks": "https://feeds.ted.com/tedtalks_video",
        "verge_video": "https://www.theverge.com/rss/video/index.xml",
        "engadget_video": "https://www.engadget.com/rss/video.xml",
        "techcrunch_video": "https://techcrunch.com/tag/video/feed/",
        "ars_technica_video": "https://feeds.arstechnica.com/arstechnica/technology-lab/video",
    }

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.feeds = config.get("feeds", self.DEFAULT_FEEDS) if config else self.DEFAULT_FEEDS
        self.timeout = config.get("timeout", 30) if config else 30
        self.max_entries_per_feed = config.get("max_entries_per_feed", 10) if config else 10

    @property
    def provider_name(self) -> str:
        return "rss_feed"

    @property
    def display_name(self) -> str:
        return "RSS/Feed Aggregator"

    async def discover_videos(
        self,
        query: Optional[str] = None,
        limit: int = 10
    ) -> ProviderResult:
        """Discover videos from configured RSS feeds."""
        all_videos = []

        # Determine which feeds to use
        feeds_to_check = list(self.feeds.items())
        if query:
            # Filter feeds by query relevance
            feeds_to_check = [
                (name, url) for name, url in feeds_to_check
                if query.lower() in name.lower()
            ]

        # Fetch from multiple feeds in parallel
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            tasks = [
                self._fetch_feed(client, name, url, self.max_entries_per_feed)
                for name, url in feeds_to_check
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Feed fetch error: {result}")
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

    async def _fetch_feed(
        self,
        client: httpx.AsyncClient,
        feed_name: str,
        feed_url: str,
        max_entries: int
    ) -> List[VideoInfo]:
        """Fetch and parse a single RSS feed."""
        try:
            response = await client.get(feed_url, headers={
                "User-Agent": "Mozilla/5.0 (compatible; ViralVideoBot/1.0; +https://github.com/viral-video-discovery)",
                "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
            })

            if response.status_code != 200:
                logger.warning(f"Feed {feed_name} returned status {response.status_code}")
                return []

            entries = _parse_rss_entries(response.text)
            videos = []
            for entry in entries[:max_entries]:
                video_info = self._parse_entry(entry, feed_name)
                if video_info:
                    videos.append(video_info)

            logger.info(f"Fetched {len(videos)} videos from {feed_name}")
            return videos

        except Exception as e:
            logger.error(f"Failed to fetch feed {feed_name}: {e}")
            return []

    def _parse_entry(self, entry, feed_name: str) -> Optional[VideoInfo]:
        """Parse a feed entry into VideoInfo."""
        # Get title
        title = entry.get('title', '').strip()
        if not title or len(title) < 3:
            return None

        # Get URL - try multiple fields
        url = (
            entry.get('link') or
            entry.get('id') or
            (entry.get('links', [{}])[0].get('href') if entry.get('links') else None)
        )
        if not url:
            return None

        # Get description
        description = (
            entry.get('summary') or
            entry.get('description') or
            entry.get('content', [{}])[0].get('value') if entry.get('content') else None
        )
        if description:
            # Clean HTML from description
            import re
            description = re.sub('<[^<]+?>', '', description)[:500]

        # Get thumbnail - try media:thumbnail, media:content, or enclosure
        thumbnail = None
        if 'media_thumbnail' in entry:
            thumbnail = entry.media_thumbnail[0].get('url')
        elif 'media_content' in entry:
            for content in entry.media_content:
                if content.get('medium') == 'image':
                    thumbnail = content.get('url')
                    break
        elif entry.get('links'):
            for link in entry.links:
                if link.get('rel') == 'enclosure' and link.get('type', '').startswith('image/'):
                    thumbnail = link.get('href')
                    break

        # Get creator/author
        creator = (
            entry.get('author') or
            entry.get('author_detail', {}).get('name') or
            feed_name.replace('_', ' ').title()
        )

        # Get published date
        published_at = None
        for date_field in ['published_parsed', 'updated_parsed', 'created_parsed']:
            if entry.get(date_field):
                try:
                    published_at = datetime(*entry[date_field][:6])
                    break
                except Exception:
                    continue

        # Get duration
        duration = None
        if 'media_content' in entry:
            for content in entry.media_content:
                if content.get('duration'):
                    try:
                        duration = int(float(content['duration']))
                        break
                    except Exception:
                        continue

        # Detect platform
        platform = self._detect_platform(url, feed_name)

        return VideoInfo(
            title=title,
            description=description,
            url=url,
            thumbnail_url=thumbnail,
            creator_name=creator,
            platform=platform,
            published_at=published_at,
            duration=duration,
            view_count=None,
            tags=entry.get('tags', []) if isinstance(entry.get('tags'), list) else [],
            category=self._guess_category(title, description),
            source_metadata={
                "provider": self.provider_name,
                "feed_name": feed_name,
                "feed_url": self.feeds.get(feed_name),
            }
        )

    def _detect_platform(self, url: str, feed_name: str) -> str:
        """Detect platform from URL or feed name."""
        platform_map = {
            'youtube.com': 'youtube', 'youtu.be': 'youtube',
            'vimeo.com': 'vimeo', 'dailymotion.com': 'dailymotion',
            'twitch.tv': 'twitch', 'tiktok.com': 'tiktok',
            'instagram.com': 'instagram', 'facebook.com': 'facebook',
            'twitter.com': 'twitter', 'x.com': 'twitter',
            'ted.com': 'ted', 'theverge.com': 'theverge',
            'engadget.com': 'engadget', 'techcrunch.com': 'techcrunch',
            'arstechnica.com': 'arstechnica',
        }
        for domain, platform in platform_map.items():
            if domain in url.lower():
                return platform

        # Fallback to feed name
        if 'youtube' in feed_name:
            return 'youtube'
        if 'vimeo' in feed_name:
            return 'vimeo'
        if 'dailymotion' in feed_name:
            return 'dailymotion'
        if 'ted' in feed_name:
            return 'ted'

        return 'unknown'

    def _guess_category(self, title: str, description: Optional[str]) -> str:
        """Guess category from title and description."""
        text = f"{title} {description or ''}".lower()

        categories = {
            'technology': ['tech', 'software', 'app', 'ai', 'machine learning', 'programming', 'developer', 'gadget', 'robot', 'quantum', 'cyber'],
            'gaming': ['game', 'gamer', 'playstation', 'xbox', 'nintendo', 'stream', 'esports', 'gaming', 'twitch'],
            'entertainment': ['movie', 'tv', 'actor', 'celebrity', 'comedy', 'funny', 'trailer', 'netflix', 'film'],
            'education': ['learn', 'tutorial', 'course', 'how to', 'education', 'study', 'student', 'lecture', 'lesson'],
            'science': ['science', 'research', 'experiment', 'physics', 'biology', 'chemistry', 'space', 'nasa', 'discovery'],
            'travel': ['travel', 'tourism', 'vacation', 'beach', 'mountain', 'city', 'trip', 'adventure'],
            'food': ['food', 'cooking', 'recipe', 'restaurant', 'chef', 'meal', 'tasty', 'kitchen'],
            'finance': ['money', 'finance', 'investment', 'stocks', 'crypto', 'business', 'economy', 'market'],
            'comedy': ['funny', 'humor', 'joke', 'comedy', 'laugh', 'hilarious', 'meme', 'standup'],
            'news': ['news', 'breaking', 'politics', 'world', 'current events', 'report', 'headline'],
            'health_fitness': ['health', 'fitness', 'workout', 'exercise', 'medical', 'doctor', 'wellness', 'yoga'],
            'music': ['music', 'song', 'album', 'artist', 'concert', 'band', 'singer', 'performance'],
            'sports': ['sport', 'football', 'basketball', 'soccer', 'tennis', 'olympics', 'nba', 'nfl', 'match'],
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
        """Fetch metadata by checking feeds for this URL."""
        # For RSS, metadata was already fetched during discovery
        # This could be implemented to re-fetch from the original feed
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
        """RSS feeds typically don't include engagement metrics."""
        return None

    def get_source_information(self) -> Dict[str, Any]:
        """Return information about this data source."""
        base_info = super().get_source_information()
        base_info.update({
            "feeds_configured": len(self.feeds),
            "feed_names": list(self.feeds.keys()),
        })
        return base_info


# Specialized feed providers for specific platforms
class YouTubeChannelRSSProvider(VideoProvider):
    """Discovers videos from specific YouTube channel RSS feeds."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.channel_ids = config.get("channel_ids", []) if config else []
        self.channel_usernames = config.get("channel_usernames", []) if config else []
        self.timeout = config.get("timeout", 30) if config else 30

    @property
    def provider_name(self) -> str:
        return "youtube_channel_rss"

    @property
    def display_name(self) -> str:
        return "YouTube Channel RSS"

    def _build_channel_url(self, identifier: str) -> str:
        """Build RSS URL for a channel ID or username."""
        if identifier.startswith('UC') and len(identifier) == 24:
            return f"https://www.youtube.com/feeds/videos.xml?channel_id={identifier}"
        else:
            return f"https://www.youtube.com/feeds/videos.xml?user={identifier}"

    async def discover_videos(
        self,
        query: Optional[str] = None,
        limit: int = 10
    ) -> ProviderResult:
        all_videos = []
        urls = []

        for channel_id in self.channel_ids:
            urls.append(self._build_channel_url(channel_id))
        for username in self.channel_usernames:
            urls.append(self._build_channel_url(username))

        if not urls:
            return ProviderResult(
                success=False,
                provider_name=self.provider_name,
                error_message="No YouTube channels configured",
            )

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            tasks = [self._fetch_channel_feed(client, url, limit) for url in urls]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Channel feed error: {result}")
                    continue
                all_videos.extend(result)

        return ProviderResult(
            success=True,
            provider_name=self.provider_name,
            videos=all_videos[:limit],
        )

    async def _fetch_channel_feed(self, client: httpx.AsyncClient, url: str, limit: int) -> List[VideoInfo]:
        """Fetch a single YouTube channel feed."""
        try:
            response = await client.get(url)
            if response.status_code != 200:
                return []

            entries = _parse_rss_entries(response.text)
            videos = []

            for entry in entries[:limit]:
                video = self._parse_youtube_entry(entry)
                if video:
                    videos.append(video)

            return videos
        except Exception as e:
            logger.error(f"Failed to fetch YouTube channel feed: {e}")
            return []

    def _parse_youtube_entry(self, entry) -> Optional[VideoInfo]:
        """Parse YouTube-specific entry fields."""
        title = entry.get('title', '').strip()
        if not title:
            return None

        # YouTube video URL is in yt:videoId or link
        video_id = entry.get('yt_videoid') or entry.get('media_videoid')
        if not video_id and entry.get('link'):
            # Extract from link like https://www.youtube.com/watch?v=VIDEO_ID
            import re
            match = re.search(r'[?&]v=([^&]+)', entry['link'])
            if match:
                video_id = match.group(1)

        if not video_id:
            return None

        url = f"https://www.youtube.com/watch?v={video_id}"
        thumbnail = f"https://img.youtube.com/vi/{video_id}/maxresdefault.jpg"

        creator = entry.get('author', 'Unknown')
        published_at = None
        if entry.get('published_parsed'):
            published_at = datetime(*entry.published_parsed[:6])

        return VideoInfo(
            title=title,
            description=entry.get('summary', '')[:500],
            url=url,
            thumbnail_url=thumbnail,
            creator_name=creator,
            platform='youtube',
            published_at=published_at,
            duration=None,
            view_count=None,
            tags=[],
            category='other',
            source_metadata={
                "provider": self.provider_name,
                "video_id": video_id,
            }
        )

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        return None

    async def validate_video(self, video_url: str) -> bool:
        return True

    async def fetch_engagement_metrics(self, video_url: str) -> Optional[Dict[str, int]]:
        return None


# Registration function
def register_rss_providers(registry, config: Optional[Dict[str, Any]] = None):
    """Register RSS feed providers with the registry."""
    config = config or {}

    # Main RSS aggregator
    rss_provider = RSSFeedProvider(config.get("rss_feed", {}))
    registry.register_provider("rss_feed", rss_provider)

    # YouTube channel-specific (if configured)
    yt_config = config.get("youtube_channel_rss", {})
    if yt_config.get("channel_ids") or yt_config.get("channel_usernames"):
        yt_provider = YouTubeChannelRSSProvider(yt_config)
        registry.register_provider("youtube_channel_rss", yt_provider)

    logger.info("RSS feed providers registered")