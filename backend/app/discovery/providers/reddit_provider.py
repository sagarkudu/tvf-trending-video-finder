"""Reddit Discovery Provider - Official Reddit API integration for video discovery."""

import asyncio
import logging
import os
from typing import List, Optional, Dict, Any
from datetime import datetime
import json

import httpx

from app.discovery.base.provider import VideoProvider
from app.models.source_provider_models import VideoInfo, ProviderResult

logger = logging.getLogger(__name__)


class RedditProvider(VideoProvider):
    """
    Discovers videos using Reddit API.

    Sources:
    - r/videos (general videos)
    - r/TikTokCringe (TikTok reposts)
    - r/youtubehaiku (short YouTube videos)
    - r/ContagiousLaughter (funny videos)
    - r/Instant_regret (fail videos)
    - r/Unexpected (surprise videos)
    - r/HoldMyBeer / r/Whatcouldgowrong (stunt videos)
    - r/WinStupidPrizes (consequence videos)

    Supports both:
    - Public JSON endpoints (no auth required, rate limited)
    - OAuth2 authenticated requests (higher rate limits)
    """

    BASE_URL = "https://www.reddit.com"
    OAUTH_URL = "https://oauth.reddit.com"

    VIDEO_SUBREDDITS = [
        "videos",
        "TikTokCringe",
        "youtubehaiku",
        "ContagiousLaughter",
        "Instant_regret",
        "nonononoyes",
        "Unexpected",
        "HoldMyBeer",
        "Whatcouldgowrong",
        "WinStupidPrizes",
        "InterestingAsFuck",
        "Damnthatsinteresting",
        "nextfuckinglevel",
        "BeAmazed",
        "watchpeopledieinside",
    ]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        config = config or {}

        # OAuth credentials (optional but recommended)
        self.client_id = config.get("client_id") or os.getenv("REDDIT_CLIENT_ID")
        self.client_secret = config.get("client_secret") or os.getenv("REDDIT_CLIENT_SECRET")
        self.username = config.get("username") or os.getenv("REDDIT_USERNAME")
        self.password = config.get("password") or os.getenv("REDDIT_PASSWORD")

        # Custom subreddits
        self.subreddits = config.get("subreddits", self.VIDEO_SUBREDDITS)
        self.time_filter = config.get("time_filter", "day")  # hour, day, week, month, year, all
        self.limit_per_subreddit = config.get("limit_per_subreddit", 5)

        # Rate limiting
        self.request_delay = config.get("request_delay", 1.0)

        # Auth state
        self._access_token = None
        self._token_expires = 0

    @property
    def provider_name(self) -> str:
        return "reddit"

    @property
    def display_name(self) -> str:
        return "Reddit API"

    async def _get_headers(self) -> Dict[str, str]:
        """Get headers for Reddit API requests."""
        headers = {
            "User-Agent": "ViralVideoDiscovery/1.0 (by u/YourBotName)",
        }

        # Use OAuth if credentials available
        if self.client_id and self.client_secret:
            token = await self._get_access_token()
            if token:
                headers["Authorization"] = f"Bearer {token}"
                return headers

        # Fallback to public API
        return headers

    async def _get_access_token(self) -> Optional[str]:
        """Get OAuth2 access token."""
        import time

        if self._access_token and time.time() < self._token_expires:
            return self._access_token

        if not (self.client_id and self.client_secret and self.username and self.password):
            return None

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                auth = (self.client_id, self.client_secret)
                data = {
                    "grant_type": "password",
                    "username": self.username,
                    "password": self.password,
                }
                headers = {"User-Agent": "ViralVideoDiscovery/1.0"}

                response = await client.post(
                    "https://www.reddit.com/api/v1/access_token",
                    auth=auth,
                    data=data,
                    headers=headers,
                )

                if response.status_code == 200:
                    token_data = response.json()
                    self._access_token = token_data["access_token"]
                    self._token_expires = time.time() + token_data["expires_in"] - 60
                    return self._access_token
                else:
                    logger.warning(f"Reddit OAuth failed: {response.status_code}")

        except Exception as e:
            logger.error(f"Reddit OAuth error: {e}")

        return None

    async def discover_videos(
        self,
        query: Optional[str] = None,
        limit: int = 10
    ) -> ProviderResult:
        """Discover videos from Reddit."""
        all_videos = []

        # Filter subreddits by query
        target_subreddits = self.subreddits
        if query:
            target_subreddits = [s for s in self.subreddits if query.lower() in s.lower()]

        async with httpx.AsyncClient(timeout=30) as client:
            for subreddit in target_subreddits:
                if len(all_videos) >= limit:
                    break

                try:
                    videos = await self._fetch_subreddit(client, subreddit, min(self.limit_per_subreddit, limit - len(all_videos)))
                    all_videos.extend(videos)

                    # Rate limiting
                    if self.request_delay > 0:
                        await asyncio.sleep(self.request_delay)

                except Exception as e:
                    logger.error(f"Failed to fetch r/{subreddit}: {e}")
                    continue

        # Sort by score (engagement)
        all_videos.sort(key=lambda v: v.view_count or 0, reverse=True)

        return ProviderResult(
            success=True,
            provider_name=self.provider_name,
            videos=all_videos[:limit],
        )

    async def _fetch_subreddit(self, client: httpx.AsyncClient, subreddit: str, limit: int) -> List[VideoInfo]:
        """Fetch top posts from a subreddit."""
        headers = await self._get_headers()

        # Use .json endpoint for public access
        url = f"{self.BASE_URL}/r/{subreddit}/top.json"
        params = {
            "t": self.time_filter,
            "limit": limit * 3,  # Get more to filter
            "raw_json": 1,
        }

        response = await client.get(url, headers=headers, params=params)

        if response.status_code != 200:
            logger.warning(f"Reddit r/{subreddit} returned {response.status_code}")
            return []

        data = response.json()
        videos = []

        for post in data.get("data", {}).get("children", []):
            post_data = post.get("data", {})
            video = self._parse_reddit_post(post_data, subreddit)
            if video:
                videos.append(video)

        return videos[:limit]

    def _parse_reddit_post(self, post: Dict, subreddit: str) -> Optional[VideoInfo]:
        """Parse a Reddit post for video content."""
        # Check if post has video
        is_video = post.get("is_video", False)
        media = post.get("media", {})
        secure_media = post.get("secure_media", {})
        preview = post.get("preview", {})

        video_url = None
        thumbnail = None
        duration = None
        width = None
        height = None

        # Try to get video from Reddit's native video
        if is_video and secure_media.get("reddit_video"):
            reddit_video = secure_media["reddit_video"]
            video_url = reddit_video.get("fallback_url") or reddit_video.get("hls_url")
            duration = reddit_video.get("duration")
            width = reddit_video.get("width")
            height = reddit_video.get("height")

            # Get thumbnail from preview
            if preview.get("images"):
                thumbnail = preview["images"][0].get("source", {}).get("url")

        # Check for cross-posted videos from other platforms
        if not video_url:
            url = post.get("url", "")
            if self._is_video_url(url):
                video_url = url

        # Check media_metadata for gallery/video posts
        if not video_url and post.get("media_metadata"):
            for media_id, media_data in post["media_metadata"].items():
                if media_data.get("e") == "Video":
                    variants = media_data.get("s", {})
                    if variants:
                        # Get highest quality variant
                        best_variant = max(variants.values(), key=lambda v: v.get("y", 0))
                        video_url = best_variant.get("u")
                        if video_url:
                            video_url = video_url.replace("&", "&")
                        break

        if not video_url:
            return None

        title = post.get("title", "").strip()
        if not title or len(title) < 3:
            return None

        # Use post permalink as reference
        permalink = f"https://reddit.com{post.get('permalink', '')}"
        author = post.get("author", "unknown")
        score = post.get("score", 0)
        created_utc = post.get("created_utc")

        published_at = None
        if created_utc:
            published_at = datetime.utcfromtimestamp(created_utc)

        # Get thumbnail if not set
        if not thumbnail:
            if preview.get("images"):
                thumbnail = preview["images"][0].get("source", {}).get("url")

        # Determine actual platform from video URL
        platform = self._detect_platform(video_url)

        return VideoInfo(
            title=title,
            description=post.get("selftext", "")[:500] if post.get("selftext") else None,
            url=video_url,
            thumbnail_url=thumbnail,
            creator_name=f"u/{author}",
            platform=platform,
            published_at=published_at,
            duration=duration,
            tags=[subreddit],
            category=self._guess_category(title, post.get("selftext")),
            source_metadata={
                "provider": self.provider_name,
                "subreddit": subreddit,
                "permalink": permalink,
                "score": score,
                "is_native_reddit_video": is_video,
                "reddit_id": post.get("id"),
                "upvote_ratio": post.get("upvote_ratio"),
                "num_comments": post.get("num_comments"),
            }
        )

    def _is_video_url(self, url: str) -> bool:
        """Check if URL is a video from known platforms."""
        video_patterns = [
            'youtube.com/watch', 'youtu.be/',
            'vimeo.com/', 'dailymotion.com/video',
            'twitch.tv/', 'tiktok.com/',
            'streamable.com/', 'gfycat.com/',
            'redgifs.com/', 'imgur.com/',
            'twitter.com/', 'x.com/',
            'instagram.com/reel', 'instagram.com/p/',
            'facebook.com/watch', 'facebook.com/reel',
            'reddit.com/r/videos/comments/',
        ]
        return any(pattern in url for pattern in video_patterns)

    def _detect_platform(self, url: str) -> str:
        """Detect platform from video URL."""
        platform_map = {
            'youtube.com': 'youtube', 'youtu.be': 'youtube',
            'vimeo.com': 'vimeo', 'dailymotion.com': 'dailymotion',
            'twitch.tv': 'twitch', 'tiktok.com': 'tiktok',
            'instagram.com': 'instagram', 'facebook.com': 'facebook',
            'twitter.com': 'twitter', 'x.com': 'twitter',
            'reddit.com': 'reddit', 'redd.it': 'reddit',
            'streamable.com': 'streamable', 'gfycat.com': 'gfycat',
            'redgifs.com': 'redgifs', 'imgur.com': 'imgur',
        }
        for domain, platform in platform_map.items():
            if domain in url.lower():
                return platform
        return 'reddit'

    def _deduplicate_videos(self, videos: List[VideoInfo]) -> List[VideoInfo]:
        """Deduplicate discovered records by canonical URL."""
        seen = set()
        unique = []
        for video in videos:
            key = (video.url or "").rstrip("/").lower()
            if key and key not in seen:
                seen.add(key)
                unique.append(video)
        return unique

    def _guess_category(self, title: str, description: Optional[str]) -> str:
        """Guess category from title and description."""
        text = f"{title} {description or ''}".lower()

        categories = {
            'technology': ['tech', 'software', 'ai', 'robot', 'code', 'programming', 'gadget', 'quantum'],
            'gaming': ['game', 'gaming', 'playstation', 'xbox', 'nintendo', 'minecraft', 'valorant', 'stream'],
            'comedy': ['funny', 'laugh', 'hilarious', 'meme', 'joke', 'standup', 'sketch'],
            'entertainment': ['movie', 'tv', 'trailer', 'netflix', 'film', 'hollywood'],
            'education': ['learn', 'tutorial', 'how to', 'explained', 'guide', 'lesson', 'course'],
            'science': ['science', 'space', 'nasa', 'physics', 'biology', 'research', 'discovery'],
            'news': ['news', 'breaking', 'politics', 'world', 'current'],
            'sports': ['sport', 'football', 'basketball', 'soccer', 'goal', 'touchdown', 'nba', 'nfl'],
            'health_fitness': ['health', 'fitness', 'workout', 'exercise', 'medical', 'wellness', 'yoga'],
            'music': ['music', 'song', 'artist', 'concert', 'band', 'performance'],
            'travel': ['travel', 'vacation', 'trip', 'adventure', 'explore'],
            'food': ['food', 'cooking', 'recipe', 'restaurant', 'chef', 'meal'],
            'finance': ['money', 'finance', 'crypto', 'bitcoin', 'stocks', 'trading', 'investment'],
        }

        for category, keywords in categories.items():
            if any(kw in text for kw in keywords):
                return category
        return 'other'

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        """Fetch metadata by checking Reddit for the video."""
        # For Reddit, metadata is fetched during discovery
        # Could implement searching Reddit for this URL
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
        """Fetch engagement metrics - for Reddit native videos, we have score."""
        # Could be enhanced to fetch from platform APIs
        return None


def register_reddit_provider(registry, config: Optional[Dict[str, Any]] = None):
    """Register Reddit provider with the registry."""
    config = config or {}
    provider = RedditProvider(config.get("reddit", {}))
    registry.register_provider("reddit", provider)
    logger.info("Reddit API provider registered")