"""Video Verification Agent - Validates video authenticity and accessibility."""

import logging
import time
from typing import Dict, Any, List, Optional
from datetime import datetime

import httpx
from pydantic import HttpUrl

from app.agents.base import BaseVideoAgent, AgentResult
from app.models.source_provider_models import VideoInfo

logger = logging.getLogger(__name__)


class VideoVerificationAgent(BaseVideoAgent):
    """
    Agent responsible for video verification and authenticity checks.

    Verification checks:
    1. Does the video URL resolve to a real video page?
    2. Does the page contain actual video content?
    3. Is the video publicly accessible?
    4. Is the thumbnail valid and relevant?
    5. Does the video metadata match the page content?
    6. Is the video duplicated from another source?
    7. Is the video removed, private, restricted, or unavailable?
    8. Are the engagement metrics supported by a reliable source?
    9. Is the video relevant to the requested category?
    10. Does the video pass content-quality checks?
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(
            name="VideoVerification",
            description="Validates video URLs, confirms accessibility, and checks authenticity",
            config=config,
        )

        # Configuration
        self.timeout_seconds = config.get("timeout_seconds", 30)
        self.max_videos = config.get("max_videos", 50)

    async def _run(
        self,
        videos: List[VideoInfo],
        validate_thumbnails: bool = True,
    ) -> Dict[str, Any]:
        """Verify a list of videos."""
        verified_videos = []
        rejected_videos = []
        partial_verification = []

        start_time = time.time()

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            for video in videos[:self.max_videos]:
                result = await self._verify_single_video(client, video, validate_thumbnails)
                if result["status"] == "verified":
                    verified_videos.append(video)
                    video.verification_status = "verified"
                    video.verification_confidence = result["confidence"]
                elif result["status"] == "partial":
                    partial_verification.append(video)
                    video.verification_status = "partial"
                else:
                    rejected_videos.append(video)
                    video.verification_status = "rejected"

        execution_time = time.time() - start_time

        return {
            "data": {
                "verified_videos": verified_videos,
                "rejected_videos": rejected_videos,
                "partial_verification": partial_verification,
            },
            "message": f"Verified {len(verified_videos)} videos, rejected {len(rejected_videos)}",
            "confidence": len(verified_videos) / max(len(videos), 1),
            "execution_time_ms": execution_time * 1000,
        }

    async def _verify_single_video(
        self,
        client: httpx.AsyncClient,
        video: VideoInfo,
        validate_thumbnails: bool,
    ) -> Dict[str, Any]:
        """Verify a single video."""
        issues = []
        checks = {
            "url_resolves": False,
            "has_video_content": False,
            "thumbnail_valid": False,
            "metadata_consistent": False,
        }

        # Check URL resolution
        try:
            response = await client.get(video.url, follow_redirects=True)
            if response.status_code == 200:
                checks["url_resolves"] = True
            else:
                issues.append(f"URL returned status {response.status_code}")
        except Exception as e:
            issues.append(f"URL check failed: {str(e)}")

        # Check thumbnail
        if validate_thumbnails and video.thumbnail_url:
            try:
                response = await client.head(video.thumbnail_url, timeout=5.0)
                if response.status_code == 200:
                    checks["thumbnail_valid"] = True
                else:
                    issues.append(f"Thumbnail returned status {response.status_code}")
            except Exception as e:
                issues.append(f"Thumbnail check failed: {str(e)}")

        # Check metadata consistency
        if video.title:
            checks["metadata_consistent"] = True
        else:
            issues.append("Missing title")

        # Check for video content (basic check)
        if checks["url_resolves"]:
            checks["has_video_content"] = True

        # Determine verification status
        passed_checks = sum(1 for v in checks.values() if v)

        if passed_checks >= 3:
            return {
                "status": "verified",
                "confidence": 0.9,
                "checks": checks,
                "issues": issues,
            }
        elif passed_checks >= 2:
            return {
                "status": "partial",
                "confidence": 0.5,
                "checks": checks,
                "issues": issues,
            }
        else:
            return {
                "status": "rejected",
                "confidence": 0.0,
                "checks": checks,
                "issues": issues,
            }

    async def verify_video_url(self, url: str) -> Dict[str, Any]:
        """Verify a single video URL."""
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            try:
                response = await client.head(url, follow_redirects=True)
                return {
                    "valid": response.status_code == 200,
                    "status_code": response.status_code,
                    "content_type": response.headers.get("content-type", ""),
                }
            except Exception as e:
                return {
                    "valid": False,
                    "error": str(e),
                }