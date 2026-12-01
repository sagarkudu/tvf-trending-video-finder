"""Instagram Graph API provider for authorized professional-account discovery.

Uses Meta's supported hashtag-search endpoints. It does not scrape Instagram,
use the retired Basic Display API, or claim unrestricted public-content access.
"""
import logging
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional
import httpx
from app.discovery.base.provider import VideoProvider
from app.models.source_provider_models import VideoInfo, ProviderResult

logger = logging.getLogger(__name__)


class InstagramProvider(VideoProvider):
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(config)
        self.access_token = config.get("access_token") or os.getenv("INSTAGRAM_ACCESS_TOKEN", "")
        self.user_id = config.get("user_id") or os.getenv("INSTAGRAM_USER_ID", "")
        self.version = config.get("graph_api_version") or os.getenv("META_GRAPH_API_VERSION", "v27.0")
        self.hashtags = config.get("hashtags") or ["viral", "trending", "reels"]
        self.timeout = float(config.get("timeout", 25))
        self.base_url = f"https://graph.facebook.com/{self.version}"

    @property
    def provider_name(self) -> str:
        return "instagram"

    @property
    def display_name(self) -> str:
        return "Instagram Graph API (authorized hashtag discovery)"

    async def discover_videos(self, query: Optional[str] = None, limit: int = 10) -> ProviderResult:
        if not self.access_token or not self.user_id:
            return ProviderResult(success=False, provider_name=self.provider_name,
                error_message="Instagram requires INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_USER_ID for an authorized professional account.")
        if query and query.strip():
            # A dashboard search may be a phrase; query each normalized token as a hashtag.
            terms = list(dict.fromkeys(re.findall(r"[A-Za-z0-9_]+", query)))[:5]
        else:
            terms = self.hashtags[:5]
        found: List[VideoInfo] = []
        errors: List[str] = []
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for term in terms[:5]:
                try:
                    search = await client.get(f"{self.base_url}/ig_hashtag_search", params={
                        "user_id": self.user_id, "q": term, "access_token": self.access_token})
                    search.raise_for_status()
                    ids = search.json().get("data", [])
                    if not ids:
                        continue
                    hashtag_id = ids[0]["id"]
                    media = await client.get(f"{self.base_url}/{hashtag_id}/recent_media", params={
                        "user_id": self.user_id,
                        "fields": "id,caption,media_type,media_product_type,media_url,permalink,thumbnail_url,timestamp,username,like_count,comments_count",
                        "limit": min(limit, 50), "access_token": self.access_token})
                    media.raise_for_status()
                    for item in media.json().get("data", []):
                        # Hashtag endpoint returns media of several types. The product is a video finder.
                        if item.get("media_type") != "VIDEO" and item.get("media_product_type") != "REELS":
                            continue
                        video = self._parse_media(item, term)
                        if video:
                            found.append(video)
                        if len(found) >= limit:
                            break
                except httpx.HTTPStatusError as exc:
                    body = exc.response.text[:500]
                    errors.append(f"#{term}: HTTP {exc.response.status_code} {body}")
                    logger.warning("Instagram API request failed for hashtag %s: %s", term, body)
                except (httpx.HTTPError, KeyError, ValueError) as exc:
                    errors.append(f"#{term}: {exc}")
                if len(found) >= limit:
                    break
        unique = {v.url: v for v in found if v.url}
        videos = list(unique.values())[:limit]
        if videos:
            return ProviderResult(success=True, provider_name=self.provider_name, videos=videos, total_found=len(videos))
        return ProviderResult(success=False, provider_name=self.provider_name,
            error_message="; ".join(errors) if errors else "No public video/reel results returned for the configured hashtags. Check Instagram permissions and account eligibility.")

    def _parse_media(self, item: Dict[str, Any], hashtag: str) -> Optional[VideoInfo]:
        permalink = item.get("permalink")
        if not permalink:
            return None
        caption = item.get("caption") or "Instagram video"
        timestamp = item.get("timestamp")
        published = None
        if timestamp:
            try:
                published = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            except ValueError:
                pass
        return VideoInfo(
            title=caption.splitlines()[0][:200] or "Instagram video",
            description=caption[:2000], url=permalink,
            thumbnail_url=item.get("thumbnail_url") or item.get("media_url"),
            creator_name=item.get("username"), platform="instagram", published_at=published,
            view_count=item.get("view_count"), like_count=item.get("like_count"),
            comment_count=item.get("comments_count"), tags=[hashtag],
            category=self._guess_category(caption),
            source_metadata={"provider": self.provider_name, "media_id": item.get("id"),
                "media_type": item.get("media_type"), "media_product_type": item.get("media_product_type"), "metrics_source": "instagram_graph_api"})

    @staticmethod
    def _guess_category(text: str) -> str:
        value = text.lower()
        for category, words in {
            "technology": ["tech", "ai", "coding", "software"],
            "gaming": ["game", "gaming", "playstation", "xbox"],
            "comedy": ["funny", "meme", "comedy", "laugh"],
            "education": ["learn", "tutorial", "how to", "explained"],
            "science": ["science", "space", "nasa", "research"],
            "travel": ["travel", "vacation", "trip"],
            "food": ["food", "cooking", "recipe"],
            "music": ["music", "song", "dance"],
        }.items():
            if any(word in value for word in words):
                return category
        return "other"

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        # Official API access is ID-based; never scrape an arbitrary URL.
        return None

    async def validate_video(self, video_url: str) -> bool:
        return "instagram.com/" in video_url


def register_instagram_provider(registry, config: Optional[Dict[str, Any]] = None):
    config = config or {}
    registry.register_provider("instagram", InstagramProvider(config.get("instagram", {})))
