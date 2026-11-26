"""Abstract base class for video discovery providers."""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from datetime import datetime
from app.models.source_provider_models import VideoInfo, ProviderResult


class VideoProvider(ABC):
    """
    Abstract base class for video discovery providers.

    Each provider must implement the core discovery interface.
    Providers are responsible for:
    - Discovering video URLs from their source
    - Fetching metadata for each video
    - Validating video availability
    - Returning normalized video information
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize provider with optional configuration."""
        self.config = config or {}
        self.name = self.__class__.__name__
        self.is_active = True
        self.last_success_at: Optional[datetime] = None
        self.last_failure_at: Optional[datetime] = None
        self.error_count = 0

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the provider's unique identifier name."""

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Return a human-readable display name."""

    @abstractmethod
    async def discover_videos(self, query: Optional[str] = None, limit: int = 10) -> ProviderResult:
        """
        Discover videos from this provider.

        Args:
            query: Optional search query (platform-specific)
            limit: Maximum number of videos to return

        Returns:
            ProviderResult with discovered videos or error information
        """
        pass

    @abstractmethod
    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        """
        Fetch detailed metadata for a specific video.

        Args:
            video_url: URL of the video to analyze

        Returns:
            VideoInfo with normalized metadata, or None if unavailable
        """
        pass

    async def fetch_thumbnail(self, video_info: VideoInfo) -> Optional[str]:
        """
        Fetch or validate the thumbnail URL for a video.

        Args:
            video_info: Video information containing thumbnail URL

        Returns:
            Valid thumbnail URL or None
        """
        return video_info.thumbnail_url

    async def validate_video(self, video_url: str) -> bool:
        """
        Check if a video URL is valid and accessible.

        Args:
            video_url: URL to validate

        Returns:
            True if video is accessible, False otherwise
        """
        return False

    async def fetch_engagement_metrics(self, video_url: str) -> Optional[Dict[str, int]]:
        """
        Fetch engagement metrics for a video.

        Args:
            video_url: URL of the video

        Returns:
            Dictionary with view_count, like_count, comment_count, etc.
        """
        return None

    def get_source_information(self) -> Dict[str, Any]:
        """
        Return information about this data source.

        Returns:
            Dictionary with source metadata
        """
        return {
            "provider_name": self.provider_name,
            "display_name": self.display_name,
            "is_active": self.is_active,
            "last_success_at": self.last_success_at.isoformat() if self.last_success_at else None,
            "error_count": self.error_count,
        }

    async def search_by_keywords(self, keywords: List[str], limit: int = 10) -> ProviderResult:
        """
        Search for videos using multiple keywords.

        Args:
            keywords: List of search keywords
            limit: Maximum videos per keyword

        Returns:
            ProviderResult with discovered videos
        """
        all_videos = []

        for keyword in keywords[:5]:  # Limit keywords to avoid rate limits
            result = await self.discover_videos(query=keyword, limit=limit)
            if result.success:
                all_videos.extend(result.videos)

        # Remove duplicates based on URL
        unique_urls = {}
        for video in all_videos:
            if video.url not in unique_urls:
                unique_urls[video.url] = video

        return ProviderResult(
            success=True,
            provider_name=self.provider_name,
            videos=list(unique_urls.values())[:limit],
        )

    async def fetch_category_videos(self, category: str, limit: int = 10) -> ProviderResult:
        """
        Discover videos from a specific category.

        Args:
            category: Category to search
            limit: Maximum videos to return

        Returns:
            ProviderResult with discovered videos
        """
        return await self.discover_videos(query=category, limit=limit)


# Utility function for provider health tracking
def track_provider_health(provider: VideoProvider, success: bool, error: Optional[str] = None):
    """Track provider health and update status."""
    now = datetime.utcnow()

    if success:
        provider.last_success_at = now
        provider.error_count = 0
        provider.is_active = True
    else:
        provider.last_failure_at = now
        provider.error_count += 1
        if provider.error_count > 10:
            provider.is_active = False