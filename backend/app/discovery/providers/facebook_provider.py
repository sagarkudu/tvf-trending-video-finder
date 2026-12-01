"""Facebook Graph API provider for Page-owned or explicitly authorized Page content.

Meta does not provide unrestricted keyword search across all Facebook videos.
This provider reads the configured Page feed and extracts video attachments only.
"""
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional
import httpx
from app.discovery.base.provider import VideoProvider
from app.models.source_provider_models import VideoInfo, ProviderResult

logger = logging.getLogger(__name__)


class FacebookProvider(VideoProvider):
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(config)
        self.access_token = config.get("access_token") or os.getenv("FACEBOOK_ACCESS_TOKEN", "")
        raw_ids = config.get("page_ids") or config.get("page_id") or os.getenv("FACEBOOK_PAGE_IDS") or os.getenv("FACEBOOK_PAGE_ID", "")
        self.page_ids = [str(x).strip() for x in raw_ids] if isinstance(raw_ids, list) else [x.strip() for x in str(raw_ids).split(",") if x.strip()]
        self.version = config.get("graph_api_version") or os.getenv("META_GRAPH_API_VERSION", "v27.0")
        self.timeout = float(config.get("timeout", 25))
        self.base_url = f"https://graph.facebook.com/{self.version}"

    @property
    def provider_name(self) -> str:
        return "facebook"

    @property
    def display_name(self) -> str:
        return "Facebook Graph API (authorized Page feed)"

    async def discover_videos(self, query: Optional[str] = None, limit: int = 10) -> ProviderResult:
        if not self.access_token or not self.page_ids:
            return ProviderResult(success=False, provider_name=self.provider_name,
                error_message="Facebook requires FACEBOOK_ACCESS_TOKEN and one or more FACEBOOK_PAGE_IDS that your app is authorized to read.")
        videos: List[VideoInfo] = []
        errors: List[str] = []
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for page_id in self.page_ids[:10]:
                try:
                    response = await client.get(f"{self.base_url}/{page_id}/feed", params={
                        "fields": "id,message,created_time,permalink_url,attachments{media_type,type,target,url,media,subattachments}",
                        "limit": min(limit, 50), "access_token": self.access_token})
                    response.raise_for_status()
                    for post in response.json().get("data", []):
                        for attachment in self._attachments(post.get("attachments", {})):
                            kind = str(attachment.get("media_type") or attachment.get("type") or "").lower()
                            if "video" not in kind and "reel" not in kind:
                                continue
                            message = post.get("message") or "Facebook video"
                            if query and query.lower() not in message.lower():
                                continue
                            video = self._parse_attachment(post, attachment, page_id)
                            if video:
                                videos.append(video)
                            if len(videos) >= limit:
                                break
                        if len(videos) >= limit:
                            break
                except httpx.HTTPStatusError as exc:
                    errors.append(f"Page {page_id}: HTTP {exc.response.status_code} {exc.response.text[:400]}")
                    logger.warning("Facebook Page feed request failed for %s: %s", page_id, exc.response.text[:400])
                except httpx.HTTPError as exc:
                    errors.append(f"Page {page_id}: {exc}")
                if len(videos) >= limit:
                    break
        unique = {video.url: video for video in videos if video.url}
        result = list(unique.values())[:limit]
        if result:
            return ProviderResult(success=True, provider_name=self.provider_name, videos=result, total_found=len(result))
        return ProviderResult(success=False, provider_name=self.provider_name,
            error_message="; ".join(errors) if errors else "No video attachments found in configured Page feeds. Note: Page feed access is permission-gated and does not include every Reel/video surface.")

    @staticmethod
    def _attachments(container: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not isinstance(container, dict):
            return []
        data = container.get("data") or [container]
        result: List[Dict[str, Any]] = []
        for item in data:
            result.append(item)
            nested = item.get("subattachments", {}).get("data", []) if isinstance(item, dict) else []
            result.extend(nested)
        return result

    def _parse_attachment(self, post: Dict[str, Any], attachment: Dict[str, Any], page_id: str) -> Optional[VideoInfo]:
        target = attachment.get("target") or {}
        url = target.get("url") or attachment.get("url") or post.get("permalink_url")
        if not url:
            return None
        media = attachment.get("media") or {}
        image = media.get("image") or {}
        created = post.get("created_time")
        published = None
        if created:
            try:
                published = datetime.fromisoformat(created.replace("Z", "+00:00"))
            except ValueError:
                pass
        title = (post.get("message") or "Facebook video").splitlines()[0][:200]
        return VideoInfo(title=title, description=(post.get("message") or "")[:2000] or None,
            url=url, thumbnail_url=image.get("src"), creator_name=f"Facebook Page {page_id}",
            platform="facebook", published_at=published, tags=[], category="other",
            source_metadata={"provider": self.provider_name, "post_id": post.get("id"),
                "page_id": page_id, "attachment_type": attachment.get("media_type") or attachment.get("type"),
                "is_video": True, "metrics_source": "facebook_graph_api"})

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        return None

    async def validate_video(self, video_url: str) -> bool:
        return "facebook.com/" in video_url or "fb.watch/" in video_url


def register_facebook_provider(registry, config: Optional[Dict[str, Any]] = None):
    config = config or {}
    registry.register_provider("facebook", FacebookProvider(config.get("facebook", {})))
