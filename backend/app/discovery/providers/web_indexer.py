"""Web Video Indexer Provider - Uses Playwright for browser-based discovery."""

import asyncio
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from urllib.parse import urljoin

from app.discovery.base.provider import VideoProvider
from app.models.source_provider_models import VideoInfo, ProviderResult

logger = logging.getLogger(__name__)


class WebVideoIndexerProvider(VideoProvider):
    """
    Discovers videos using browser automation (Playwright).

    This provider can access JavaScript-heavy sites and
    dynamically loaded video content that HTTP clients cannot.

    USE RESPONSIBLY:
    - Only use on sites that permit automated access
    - Respect robots.txt and rate limits
    - Add appropriate delays between requests
    - Identify your bot in User-Agent
    """

    DEFAULT_SITES = {
        "reddit_videos": {
            "url": "https://www.reddit.com/r/videos/top/?t=day",
            "selectors": {
                "container": "[data-testid='post-container']",
                "title": "[data-click-id='title'], h3",
                "link": "a[data-click-id='title'], a[href*='/comments/']",
                "thumbnail": "img[src*='preview'], img[src*='thumbnail']",
                "score": "[data-testid='post-score']",
            },
            "is_video_page": False,
            "base_url": "https://www.reddit.com",
        },
        "reddit_tiktok": {
            "url": "https://www.reddit.com/r/TikTokCringe/top/?t=day",
            "selectors": {
                "container": "[data-testid='post-container']",
                "title": "[data-click-id='title'], h3",
                "link": "a[data-click-id='title'], a[href*='/comments/']",
                "thumbnail": "img[src*='preview'], img[src*='thumbnail']",
            },
            "is_video_page": False,
            "base_url": "https://www.reddit.com",
        },
    }

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.sites = config.get("sites", self.DEFAULT_SITES) if config else self.DEFAULT_SITES
        self.timeout = config.get("timeout", 60) if config else 60
        self.max_per_site = config.get("max_per_site", 10) if config else 10
        self.headless = config.get("headless", True) if config else True
        self.delay_between_sites = config.get("delay_between_sites", 2) if config else 2

    @property
    def provider_name(self) -> str:
        return "web_indexer"

    @property
    def display_name(self) -> str:
        return "Web Video Indexer (Playwright)"

    async def discover_videos(
        self,
        query: Optional[str] = None,
        limit: int = 10
    ) -> ProviderResult:
        """Discover videos using Playwright browser automation."""
        all_videos = []

        # Check if Playwright is available
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.warning("Playwright not installed, skipping web indexer")
            return ProviderResult(
                success=False,
                provider_name=self.provider_name,
                error_message="Playwright not installed",
            )

        # Filter sites by query
        sites_to_check = list(self.sites.items())
        if query:
            sites_to_check = [
                (name, config) for name, config in sites_to_check
                if query.lower() in name.lower()
            ]

        # Use Playwright to fetch from each site
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)

            for site_name, site_config in sites_to_check:
                try:
                    videos = await self._fetch_site(browser, site_name, site_config, min(self.max_per_site, limit))
                    all_videos.extend(videos)

                    # Be polite - delay between sites
                    if self.delay_between_sites > 0:
                        await asyncio.sleep(self.delay_between_sites)

                except Exception as e:
                    logger.error(f"Failed to fetch from {site_name}: {e}")
                    continue

            await browser.close()

        # Deduplicate and limit
        unique_videos = self._deduplicate_videos(all_videos)
        limited_videos = unique_videos[:limit]

        return ProviderResult(
            success=True,
            provider_name=self.provider_name,
            videos=limited_videos,
        )

    async def _fetch_site(
        self,
        browser,
        site_name: str,
        config: Dict[str, Any],
        max_items: int
    ) -> List[VideoInfo]:
        """Fetch videos from a single site using Playwright."""
        page = await browser.new_page()
        page.set_default_timeout(self.timeout * 1000)

        try:
            url = config["url"]
            selectors = config["selectors"]
            base_url = config.get("base_url", "")
            is_video_page = config.get("is_video_page", False)

            # Navigate to page
            await page.goto(url, wait_until="domcontentloaded", timeout=self.timeout * 1000)
            await page.wait_for_load_state("domcontentloaded")

            # Wait for content to load
            await page.wait_for_selector(selectors["container"], timeout=10000)

            # Scroll to load more content (for infinite scroll sites)
            await self._scroll_page(page)

            # Extract video data
            videos = await self._extract_videos(page, selectors, base_url, site_name, max_items, is_video_page)

            logger.info(f"Fetched {len(videos)} videos from {site_name}")
            return videos

        except Exception as e:
            logger.error(f"Error fetching {site_name}: {e}")
            return []
        finally:
            await page.close()

    async def _scroll_page(self, page, scrolls: int = 3):
        """Scroll page to load more content."""
        for _ in range(scrolls):
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(1000)

    async def _extract_videos(
        self,
        page,
        selectors: Dict[str, str],
        base_url: str,
        site_name: str,
        max_items: int,
        is_video_page: bool
    ) -> List[VideoInfo]:
        """Extract video information from page."""
        videos = []

        # Get all container elements
        containers = await page.query_selector_all(selectors["container"])

        for i, container in enumerate(containers[:max_items]):
            try:
                video = await self._parse_container(
                    container, selectors, base_url, site_name, is_video_page
                )
                if video:
                    videos.append(video)
            except Exception as e:
                logger.debug(f"Failed to parse container {i} from {site_name}: {e}")
                continue

        return videos

    async def _parse_container(
        self,
        container,
        selectors: Dict[str, str],
        base_url: str,
        site_name: str,
        is_video_page: bool
    ) -> Optional[VideoInfo]:
        """Parse a container element for video info."""
        # Get title
        title_elem = await container.query_selector(selectors["title"])
        if not title_elem:
            return None

        title = await title_elem.inner_text()
        title = title.strip()
        if not title or len(title) < 3:
            return None

        # Get link
        link_elem = await container.query_selector(selectors["link"])
        if not link_elem:
            return None

        url = await link_elem.get_attribute("href")
        if not url:
            return None

        # Make absolute
        if url.startswith('//'):
            url = 'https:' + url
        elif url.startswith('/'):
            url = urljoin(base_url, url)

        # For non-video pages (like Reddit), we need to follow the link
        # to get the actual video URL - this is simplified
        if not is_video_page:
            # Check if this is a direct video link or a comments page
            if self._is_direct_video_url(url):
                pass  # It's a direct video link
            else:
                # It's likely a comments/discussion page
                # We could follow it, but for now just use as reference
                pass

        # Get thumbnail
        thumbnail = None
        if "thumbnail" in selectors:
            thumb_elem = await container.query_selector(selectors["thumbnail"])
            if thumb_elem:
                thumbnail = await thumb_elem.get_attribute("src")
                if not thumbnail:
                    thumbnail = await thumb_elem.get_attribute("data-src")
                if thumbnail and thumbnail.startswith('//'):
                    thumbnail = 'https:' + thumbnail

        # Get score/engagement (for Reddit, HN)
        score = None
        if "score" in selectors:
            score_elem = await container.query_selector(selectors["score"])
            if score_elem:
                score_text = await score_elem.inner_text()
                try:
                    score = int(score_text.replace(',', '').replace('k', '000').replace('K', '000'))
                except Exception:
                    pass

        # Detect platform
        platform = self._detect_platform(site_name, url)

        return VideoInfo(
            title=title,
            description=None,
            url=url,
            thumbnail_url=thumbnail,
            creator_name=site_name.replace('_', ' ').title(),
            platform=platform,
            published_at=None,
            duration=None,
            view_count=score,
            tags=[],
            category=self._guess_category(title, None),
            source_metadata={
                "provider": self.provider_name,
                "site_name": site_name,
                "site_url": url,
                "score": score,
            }
        )

    def _is_direct_video_url(self, url: str) -> bool:
        """Check if URL is a direct video link."""
        video_domains = [
            'youtube.com/watch', 'youtu.be/',
            'vimeo.com/', 'dailymotion.com/video',
            'twitch.tv/', 'tiktok.com/',
            'twitter.com/', 'x.com/',
            'instagram.com/reel', 'instagram.com/p/',
            'facebook.com/watch', 'facebook.com/reel',
            
        ]
        return any(domain in url for domain in video_domains)

    def _detect_platform(self, site_name: str, url: str) -> str:
        """Detect platform from site name or URL."""
        # First check URL
        platform_map = {
            'youtube.com': 'youtube', 'youtu.be': 'youtube',
            'vimeo.com': 'vimeo', 'dailymotion.com': 'dailymotion',
            'twitch.tv': 'twitch', 'tiktok.com': 'tiktok',
            'instagram.com': 'instagram', 'facebook.com': 'facebook',
            'twitter.com': 'twitter', 'x.com': 'twitter',
            'reddit.com': 'reddit', 'redd.it': 'reddit',
            'news.ycombinator.com': 'hacker_news',
            'producthunt.com': 'product_hunt',
        }
        for domain, platform in platform_map.items():
            if domain in url.lower():
                return platform

        # Fallback to site name
        site_platform_map = {
            'reddit_videos': 'reddit',
            'reddit_tiktok': 'reddit',
            'hacker_news': 'hacker_news',
            'product_hunt': 'product_hunt',
        }
        return site_platform_map.get(site_name, site_name)

    def _guess_category(self, title: str, description: Optional[str]) -> str:
        """Guess category from title."""
        text = title.lower()

        categories = {
            'technology': ['tech', 'software', 'app', 'ai', 'machine learning', 'programming', 'developer', 'gadget', 'robot', 'quantum', 'cyber', 'startup', 'code', 'api'],
            'gaming': ['game', 'gamer', 'playstation', 'xbox', 'nintendo', 'stream', 'esports', 'gaming', 'twitch', 'steam', 'console', 'minecraft', 'valorant'],
            'entertainment': ['movie', 'tv', 'actor', 'celebrity', 'comedy', 'funny', 'trailer', 'netflix', 'film', 'hollywood', 'streaming', 'series', 'show'],
            'education': ['learn', 'tutorial', 'course', 'how to', 'education', 'study', 'student', 'lecture', 'lesson', 'explained', 'guide'],
            'science': ['science', 'research', 'experiment', 'physics', 'biology', 'chemistry', 'space', 'nasa', 'discovery', 'climate', 'environment', 'biology'],
            'travel': ['travel', 'tourism', 'vacation', 'beach', 'mountain', 'city', 'trip', 'adventure', 'explore'],
            'food': ['food', 'cooking', 'recipe', 'restaurant', 'chef', 'meal', 'tasty', 'kitchen', 'cuisine'],
            'finance': ['money', 'finance', 'investment', 'stocks', 'crypto', 'business', 'economy', 'market', 'trading', 'banking', 'bitcoin', 'ethereum'],
            'comedy': ['funny', 'humor', 'joke', 'comedy', 'laugh', 'hilarious', 'meme', 'standup', 'sketch', 'roast'],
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
        """Fetch metadata by visiting the video page with Playwright."""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return None

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=self.headless)
                page = await browser.new_page()
                page.set_default_timeout(self.timeout * 1000)

                await page.goto(video_url, wait_until="networkidle")

                # Try to get Open Graph metadata
                title = await page.get_attribute('meta[property="og:title"]', 'content')
                description = await page.get_attribute('meta[property="og:description"]', 'content')
                thumbnail = await page.get_attribute('meta[property="og:image"]', 'content')
                creator = await page.get_attribute('meta[property="og:site_name"]', 'content')
                duration = await page.get_attribute('meta[property="og:video:duration"]', 'content')
                published = await page.get_attribute('meta[property="og:video:release_date"]', 'content')

                await browser.close()

                return VideoInfo(
                    title=title or "Unknown",
                    description=description,
                    url=video_url,
                    thumbnail_url=thumbnail,
                    creator_name=creator,
                    platform=self._detect_platform("", video_url),
                    published_at=datetime.fromisoformat(published) if published else None,
                    duration=int(duration) if duration and duration.isdigit() else None,
                    view_count=None,
                    tags=[],
                    category=self._guess_category(title or "", description),
                    source_metadata={"provider": self.provider_name},
                )
        except Exception as e:
            logger.error(f"Failed to fetch metadata for {video_url}: {e}")
            return None

    async def validate_video(self, video_url: str) -> bool:
        """Validate video using Playwright."""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return False

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=self.headless)
                page = await browser.new_page()
                page.set_default_timeout(15000)

                response = await page.goto(video_url, wait_until="domcontentloaded")
                await browser.close()

                return response is not None and response.ok
        except Exception:
            return False

    async def fetch_engagement_metrics(self, video_url: str) -> Optional[Dict[str, int]]:
        """Fetch engagement metrics using Playwright."""
        # Could be implemented for specific platforms
        return None


# Registration function
def register_web_indexer(registry, config: Optional[Dict[str, Any]] = None):
    """Register web indexer provider with the registry."""
    config = config or {}
    provider = WebVideoIndexerProvider(config.get("web_indexer", {}))
    registry.register_provider("web_indexer", provider)
    logger.info("Web Video Indexer provider registered")


# Optional: Reddit-specific provider for better video extraction
class RedditVideoProvider(VideoProvider):
    """Specialized Reddit video discovery using their API."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.subreddits = config.get("subreddits", [
            "videos", "TikTokCringe", "youtubehaiku", "ContagiousLaughter",
            "Instant_regret", "nonononoyes", "Unexpected", "HoldMyBeer",
            "Whatcouldgowrong", "WinStupidPrizes"
        ]) if config else [
            "videos", "TikTokCringe", "youtubehaiku", "ContagiousLaughter",
            "Instant_regret", "nonononoyes", "Unexpected", "HoldMyBeer",
            "Whatcouldgowrong", "WinStupidPrizes"
        ]
        self.timeout = config.get("timeout", 30) if config else 30
        self.limit_per_subreddit = config.get("limit_per_subreddit", 5) if config else 5

    @property
    def provider_name(self) -> str:
        return "reddit_video"

    @property
    def display_name(self) -> str:
        return "Reddit Video API"

    async def discover_videos(
        self,
        query: Optional[str] = None,
        limit: int = 10
    ) -> ProviderResult:
        """Discover videos from Reddit using their JSON API."""
        import httpx

        all_videos = []

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            tasks = [
                self._fetch_subreddit(client, subreddit, self.limit_per_subreddit)
                for subreddit in self.subreddits
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Reddit fetch error: {result}")
                    continue
                all_videos.extend(result)

        # Filter by query if provided
        if query:
            query_lower = query.lower()
            all_videos = [
                v for v in all_videos
                if query_lower in v.title.lower() or (v.description and query_lower in v.description.lower())
            ]

        # Sort by score (engagement) descending
        all_videos.sort(key=lambda v: v.view_count or 0, reverse=True)

        return ProviderResult(
            success=True,
            provider_name=self.provider_name,
            videos=all_videos[:limit],
        )

    async def _fetch_subreddit(self, client, subreddit: str, limit: int) -> List[VideoInfo]:
        """Fetch top posts from a subreddit."""
        try:
            url = f"https://www.reddit.com/r/{subreddit}/top.json"
            params = {"t": "day", "limit": limit * 2}  # Get more to filter

            response = await client.get(url, headers={
                "User-Agent": "Mozilla/5.0 ViralVideoDiscovery/1.0"
            })

            if response.status_code != 200:
                return []

            data = response.json()
            videos = []

            for post in data.get("data", {}).get("children", []):
                post_data = post.get("data", {})
                video = self._parse_reddit_post(post_data, subreddit)
                if video:
                    videos.append(video)

            return videos[:limit]

        except Exception as e:
            logger.error(f"Failed to fetch r/{subreddit}: {e}")
            return []

    def _parse_reddit_post(self, post: Dict, subreddit: str) -> Optional[VideoInfo]:
        """Parse a Reddit post for video content."""
        # Check if post has video
        is_video = post.get("is_video", False)
        media = post.get("media", {})
        secure_media = post.get("secure_media", {})

        video_url = None
        thumbnail = None
        duration = None

        # Try to get video from Reddit's native video
        if is_video and secure_media.get("reddit_video"):
            reddit_video = secure_media["reddit_video"]
            video_url = reddit_video.get("fallback_url")
            duration = reddit_video.get("duration")
            thumbnail = post.get("preview", {}).get("images", [{}])[0].get("source", {}).get("url")

        # Check for cross-posted videos from other platforms
        if not video_url:
            # Check for YouTube, Vimeo, etc. in URL
            url = post.get("url", "")
            if self._is_video_url(url):
                video_url = url

        # Also check media_metadata for gallery/video posts
        if not video_url and post.get("media_metadata"):
            for media_id, media_data in post["media_metadata"].items():
                if media_data.get("e") == "Video":
                    # Reddit gallery video
                    variants = media_data.get("s", {})
                    if variants:
                        video_url = list(variants.values())[0].get("u")
                        break

        if not video_url:
            return None

        title = post.get("title", "").strip()
        if not title or len(title) < 3:
            return None

        score = post.get("score", 0)
        permalink = f"https://reddit.com{post.get('permalink', '')}"
        author = post.get("author", "unknown")

        return VideoInfo(
            title=title,
            description=post.get("selftext", "")[:500] if post.get("selftext") else None,
            url=video_url,
            thumbnail_url=thumbnail,
            creator_name=f"u/{author}",
            platform="reddit",
            published_at=None,
            duration=duration,
            view_count=score,
            tags=[subreddit],
            category=self._guess_category(title, None),
            source_metadata={
                "provider": self.provider_name,
                "subreddit": subreddit,
                "permalink": permalink,
                "score": score,
                "is_native": is_video,
            }
        )

    def _is_video_url(self, url: str) -> bool:
        video_domains = [
            'youtube.com/watch', 'youtu.be/',
            'vimeo.com/', 'dailymotion.com/video',
            'twitch.tv/', 'tiktok.com/',
            'streamable.com/', 'gfycat.com/',
            'redgifs.com/', 'imgur.com/',
        ]
        return any(domain in url for domain in video_domains)

    def _guess_category(self, title: str, description: Optional[str]) -> str:
        text = title.lower()
        categories = {
            'technology': ['tech', 'software', 'ai', 'robot', 'code', 'programming'],
            'gaming': ['game', 'gaming', 'playstation', 'xbox', 'nintendo', 'minecraft'],
            'entertainment': ['movie', 'tv', 'funny', 'comedy', 'trailer', 'netflix'],
            'education': ['learn', 'tutorial', 'how to', 'explained', 'guide'],
            'science': ['science', 'space', 'nasa', 'physics', 'biology', 'research'],
            'comedy': ['funny', 'laugh', 'hilarious', 'meme', 'joke'],
            'news': ['news', 'breaking', 'politics', 'world'],
            'sports': ['sport', 'football', 'basketball', 'soccer', 'goal', 'touchdown'],
        }
        for category, keywords in categories.items():
            if any(kw in text for kw in keywords):
                return category
        return 'other'

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        return None

    async def validate_video(self, video_url: str) -> bool:
        return True

    async def fetch_engagement_metrics(self, video_url: str) -> Optional[Dict[str, int]]:
        return None


def register_reddit_provider(registry, config: Optional[Dict[str, Any]] = None):
    """Register Reddit video provider."""
    config = config or {}
    provider = RedditVideoProvider(config.get("reddit_video", {}))
    registry.register_provider("reddit_video", provider)
    logger.info("Reddit Video provider registered")