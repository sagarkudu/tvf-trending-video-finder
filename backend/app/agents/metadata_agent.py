"""Metadata Extraction Agent - Extracts video details from discovery sources."""

import logging
from typing import Dict, Any, List, Optional

from app.agents.base import BaseVideoAgent, AgentResult
from app.models.source_provider_models import VideoInfo

logger = logging.getLogger(__name__)


class MetadataExtractionAgent(BaseVideoAgent):
    """
    Agent responsible for extracting video metadata.

    Responsibilities:
    - Extract video title
    - Extract video description
    - Identify creator or publisher
    - Identify source platform or website
    - Retrieve publication date
    - Retrieve thumbnail URL
    - Extract available views, likes, comments, and shares
    - Extract video duration and category
    - Never generate fake metadata
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(
            name="MetadataExtraction",
            description="Extracts and normalizes video metadata from discovery results",
            config=config,
        )

        # Configuration
        self.max_videos = config.get("max_videos", 100)

    async def _run(
        self,
        videos: List[VideoInfo],
    ) -> Dict[str, Any]:
        """Extract metadata for a list of videos."""
        extracted_count = 0

        for video in videos[:self.max_videos]:
            # Metadata should already be extracted during discovery
            # This agent validates and normalizes the extracted data
            if self._validate_video_info(video):
                extracted_count += 1
            else:
                logger.warning(f"Invalid video info for: {video.url}")

        return {
            "data": {
                "extracted_count": extracted_count,
                "videos": videos[:extracted_count],
            },
            "message": f"Extracted metadata for {extracted_count} videos",
            "confidence": min(1.0, extracted_count / max(len(videos), 1)) if videos else 0.0,
        }

    def _validate_video_info(self, video: VideoInfo) -> bool:
        """Validate that video info has required fields."""
        if not video.title:
            return False
        if not video.url:
            return False
        return True

    async def extract_from_url(self, url: str) -> Optional[VideoInfo]:
        """Extract video metadata from a URL."""
        # This would be implemented by specific providers
        # For now, return None
        return None

    def normalize_platform(self, platform: str) -> str:
        """Normalize platform names."""
        platform_map = {
            "youtube.com": "youtube",
            "youtu.be": "youtube",
            "vimeo.com": "vimeo",
            "tiktok.com": "tiktok",
            "instagram.com": "instagram",
            "twitter.com": "twitter",
            "facebook.com": "facebook",
            "reddit.com": "reddit",
        }

        for domain, normalized in platform_map.items():
            if domain in platform:
                return normalized

        return platform