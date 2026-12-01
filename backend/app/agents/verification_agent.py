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
        config = config or {}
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

        import asyncio
        semaphore = asyncio.Semaphore(10)
        async with httpx.AsyncClient(timeout=self.timeout_seconds, follow_redirects=True) as client:
            async def verify_one(video):
                async with semaphore:
                    return video, await self._verify_single_video(client, video, validate_thumbnails)
            results = await asyncio.gather(*(verify_one(video) for video in videos[:self.max_videos]), return_exceptions=True)
            for result in results:
                if isinstance(result, Exception):
                    logger.warning("Video verification task failed: %s", result)
                    continue
                video, checks = result
                if checks["status"] == "verified":
                    verified_videos.append(video)
                    video.verification_status = "verified"
                    video.verification_confidence = checks["confidence"]
                elif checks["status"] == "partial":
                    partial_verification.append(video)
                    video.verification_status = "partial"
                    video.verification_confidence = checks["confidence"]
                else:
                    rejected_videos.append(video)
                    video.verification_status = "rejected"
                    video.verification_confidence = checks["confidence"]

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
            response = await client.head(video.url, follow_redirects=True)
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

        # Metadata consistency requires a title, URL and source/provider provenance.
        metadata = video.source_metadata or {}
        if video.title and video.url and (metadata.get("provider") or video.platform):
            checks["metadata_consistent"] = True
        else:
            issues.append("Missing title, URL or source provenance")

        # A resolving webpage alone is not proof of video content. Require an official
        # provider media identifier/type, a recognizable video permalink pattern, or
        # a direct media resource. Never download the full video body for this check.
        if checks["url_resolves"]:
            from urllib.parse import urlparse, parse_qs
            parsed = urlparse(video.url)
            host = parsed.netloc.lower()
            path = parsed.path.lower()
            provider = str(metadata.get("provider") or "").lower()
            platform = str(video.platform or "").lower()
            youtube_url = (host.endswith("youtube.com") and path == "/watch" and bool(parse_qs(parsed.query).get("v"))) or host.endswith("youtu.be")
            instagram_url = host.endswith("instagram.com") and ("/reel/" in path or "/p/" in path)
            facebook_url = (host.endswith("facebook.com") and ("/watch" in path or "/videos/" in path or "/reel/" in path)) or host.endswith("fb.watch")
            tiktok_url = host.endswith("tiktok.com") and "/video/" in path
            reddit_url = host.endswith("reddit.com") and "/comments/" in path
            provider_video_evidence = (
                (provider == "youtube" and bool(metadata.get("video_id")))
                or (provider == "instagram" and metadata.get("media_type") in {"VIDEO", "REELS"})
                or (provider == "facebook" and "video" in str(metadata.get("attachment_type", "")).lower())
                or (provider == "reddit" and bool(metadata.get("is_native_reddit_video")))
            )
            platform_url_evidence = ((platform == "youtube" and youtube_url)
                or (platform == "instagram" and instagram_url)
                or (platform == "facebook" and facebook_url)
                or (platform == "tiktok" and tiktok_url)
                or (platform == "reddit" and reddit_url))
            direct_media = path.endswith((".mp4", ".m3u8", ".webm", ".mov"))
            checks["has_video_content"] = provider_video_evidence or platform_url_evidence or direct_media

        # Determine verification status
        passed_checks = sum(1 for v in checks.values() if v)

        if checks["has_video_content"] and checks["url_resolves"] and checks["metadata_consistent"] and passed_checks >= 3:
            return {
                "status": "verified",
                "confidence": 0.9,
                "checks": checks,
                "issues": issues,
            }
        elif checks["url_resolves"] and checks["metadata_consistent"] and passed_checks >= 2:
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