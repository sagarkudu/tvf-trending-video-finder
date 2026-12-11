"""Third-party Facebook Page feed video discovery.

Reads eligible video attachments from approved Page /feed edges. The Page
/videos edge is not a supported read operation, and the Page VideoReels edge
is not readable for discovering published Reels. Meta permissions still apply.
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
        # Public discovery targets must be explicitly supplied. Never silently
        # treat the connected/owned Page as a public-trending source.
        def _ids(value):
            if isinstance(value, list):
                return [str(item).strip() for item in value if str(item).strip()]
            return [item.strip() for item in str(value or "").split(",") if item.strip()]

        own_ids = set(_ids(config.get("own_page_ids") or os.getenv("FACEBOOK_OWN_PAGE_IDS", "")))
        own_ids.update(_ids(config.get("page_id") or os.getenv("FACEBOOK_PAGE_ID", "")))
        configured_public_ids = (
            config.get("public_page_ids")
            or os.getenv("FACEBOOK_PUBLIC_PAGE_IDS")
            or config.get("page_ids")
            or os.getenv("FACEBOOK_PAGE_IDS", "")
        )
        requested_ids = _ids(configured_public_ids)
        self.excluded_own_page_ids = sorted(set(requested_ids).intersection(own_ids))
        self.page_ids = list(dict.fromkeys(page_id for page_id in requested_ids if page_id not in own_ids))
        self.own_page_ids = sorted(own_ids)
        self.version = config.get("graph_api_version") or os.getenv("META_GRAPH_API_VERSION", "v27.0")
        self.timeout = float(config.get("timeout", 25))
        self.base_url = f"https://graph.facebook.com/{self.version}"
        self.connection_state = (
            "credentials_missing" if not self.access_token else
            "no_public_targets" if not self.page_ids else "configured"
        )
        # Keep the optional Graph API provider out of global discovery unless
        # explicit authorized Page targets are configured. Global indexed
        # Public discovery is handled by SocialCrawl; this provider is only for authorized Graph API Pages.
        self.is_active = bool(self.access_token and self.page_ids)
        self.last_error_code: Optional[int] = None
        self.last_error_type: Optional[str] = None
        self.last_error_message: Optional[str] = None

    @property
    def provider_name(self) -> str:
        return "facebook"

    @property
    def display_name(self) -> str:
        return "Facebook Graph API (authorized Page videos)"

    async def discover_videos(self, query: Optional[str] = None, limit: int = 10) -> ProviderResult:
        if not self.access_token:
            self.connection_state = "credentials_missing"
            self.last_error_message = "FACEBOOK_ACCESS_TOKEN is not configured."
            return ProviderResult(
                success=False,
                provider_name=self.provider_name,
                error_message="Facebook discovery requires FACEBOOK_ACCESS_TOKEN and approved third-party Page IDs in FACEBOOK_PUBLIC_PAGE_IDS (legacy FACEBOOK_PAGE_IDS is also accepted).",
            )
        if not self.page_ids:
            self.connection_state = "no_public_targets"
            self.last_error_message = "No eligible third-party Page IDs are configured."
            detail = " Configured Page IDs matched your own Page and were excluded." if self.excluded_own_page_ids else ""
            return ProviderResult(
                success=False,
                provider_name=self.provider_name,
                error_message=(
                    "No third-party Facebook Pages are configured. Add approved Page IDs to "
                    "FACEBOOK_PUBLIC_PAGE_IDS; your own Page is intentionally excluded. "
                    "Meta Page Public Content Access approval may be required. The Graph API "
                    "does not provide a global trending feed or a readable Page Reels discovery edge." + detail
                ),
            )

        videos: List[VideoInfo] = []
        diagnostics: List[str] = []
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for page_id in self.page_ids[:10]:
                # Page /feed is the supported read surface for Page posts. Do not
                # call /{page-id}/videos: Meta documents that edge as non-readable.
                try:
                    response = await client.get(
                        f"{self.base_url}/{page_id}/feed",
                        params={
                            "fields": "id,message,created_time,permalink_url,likes.limit(0).summary(true),reactions.type(LIKE).limit(0).summary(true),comments.limit(0).summary(true),attachments{media_type,type,target,url,media,subattachments}",
                            "limit": min(max(limit, 1), 100),
                            "access_token": self.access_token,
                        },
                    )
                    response.raise_for_status()
                    payload = response.json()
                    for post in payload.get("data", []):
                        for attachment in self._attachments(post.get("attachments", {})):
                            kind = str(attachment.get("media_type") or attachment.get("type") or "").lower()
                            if not any(marker in kind for marker in ("video", "reel")):
                                continue
                            video = self._parse_attachment(post, attachment, page_id)
                            if video and self._matches_query(video, query):
                                videos.append(video)
                            if len(videos) >= limit:
                                break
                        if len(videos) >= limit:
                            break
                    if not payload.get("data"):
                        diagnostics.append(f"Page {page_id}: /feed returned zero posts")
                except httpx.HTTPStatusError as exc:
                    graph_error = {}
                    try:
                        graph_error = exc.response.json().get("error", {})
                        detail = f"code={graph_error.get('code')} type={graph_error.get('type')} message={graph_error.get('message')}"
                    except Exception:
                        detail = f"HTTP {exc.response.status_code}"
                    self._record_graph_error(graph_error, diagnostics, page_id, "/feed", detail)
                    logger.warning("Facebook /feed failed for Page %s: %s", page_id, detail)
                except (httpx.HTTPError, ValueError) as exc:
                    self.connection_state = "connection_error"
                    diagnostics.append(f"Page {page_id}: /feed request failed ({type(exc).__name__})")
                    logger.warning("Facebook /feed request failed for Page %s: %s", page_id, exc)
                if len(videos) >= limit:
                    break

        unique = {video.url: video for video in videos if video.url}
        result = list(unique.values())[:limit]
        if result:
            self.connection_state = "configured"
            self.last_error_code = None
            self.last_error_type = None
            self.last_error_message = None
            return ProviderResult(success=True, provider_name=self.provider_name, videos=result, total_found=len(result))

        if self.connection_state not in {"permission_error", "auth_error", "target_error", "connection_error"}:
            self.connection_state = "no_results"
        suffix = "; ".join(diagnostics) if diagnostics else "No video attachments returned by Meta Graph API"
        self.last_error_message = suffix
        return ProviderResult(
            success=False,
            provider_name=self.provider_name,
            error_message=(
                "No eligible Page-feed video attachments were returned. Meta's Page VideoReels edge "
                "is not a readable discovery edge, so this provider cannot enumerate Reels. " + suffix
            ),
        )

    def _record_graph_error(self, graph_error: Dict[str, Any], diagnostics: List[str],
                            page_id: str, edge: str, detail: str) -> None:
        """Classify Meta Graph API failures without exposing access tokens."""
        code = graph_error.get("code")
        error_type = graph_error.get("type")
        message = str(graph_error.get("message") or detail)
        self.last_error_code = code if isinstance(code, int) else None
        self.last_error_type = str(error_type) if error_type else None
        self.last_error_message = message[:500]
        if code == 190:
            self.connection_state = "auth_error"
        elif code in (10, 200) or str(error_type).lower() in {"oauthexception", "permissionerror"}:
            self.connection_state = "permission_error"
        elif code in (100, 803):
            self.connection_state = "target_error"
        else:
            self.connection_state = "connection_error"
        diagnostics.append(f"Page {page_id}: {edge} failed ({detail})")

    @staticmethod
    def _matches_query(video: VideoInfo, query: Optional[str]) -> bool:
        if not query:
            return True
        haystack = f"{video.title} {video.description or ''}".lower()
        return query.lower() in haystack

    @staticmethod
    def _parse_created(value: Optional[str]):
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError):
            return None

    def _parse_page_video(self, item: Dict[str, Any], page_id: str) -> Optional[VideoInfo]:
        video_id = item.get("id")
        url = item.get("permalink_url")
        if not url and video_id:
            url = f"https://www.facebook.com/{video_id}"
        if not url:
            return None
        description = item.get("description") or ""
        title = item.get("title") or (description.splitlines()[0][:200] if description else "Facebook video")
        return VideoInfo(
            title=title[:200],
            description=description[:2000] or None,
            url=url,
            thumbnail_url=item.get("picture"),
            creator_name=f"Facebook Page {page_id}",
            platform="facebook",
            published_at=self._parse_created(item.get("created_time")),
            like_count=self._summary_count(item.get("likes")) or self._summary_count(item.get("reactions")),
            comment_count=self._summary_count(item.get("comments")),
            tags=[],
            category="other",
            source_metadata={
                "provider": self.provider_name,
                "video_id": video_id,
                "page_id": page_id,
                "is_video": True,
                "metrics_source": "facebook_graph_api",
            },
        )

    @staticmethod
    def _attachments(container: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not isinstance(container, dict):
            return []
        data = container.get("data") or [container]
        result: List[Dict[str, Any]] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            result.append(item)
            nested = item.get("subattachments", {}).get("data", [])
            result.extend(x for x in nested if isinstance(x, dict))
        return result

    def _parse_attachment(self, post: Dict[str, Any], attachment: Dict[str, Any], page_id: str) -> Optional[VideoInfo]:
        target = attachment.get("target") or {}
        url = target.get("url") or attachment.get("url") or post.get("permalink_url")
        if not url:
            return None
        media = attachment.get("media") or {}
        image = media.get("image") or {}
        created = self._parse_created(post.get("created_time"))
        message = post.get("message") or "Facebook video"
        likes = self._summary_count(post.get("likes")) or self._summary_count(post.get("reactions"))
        comments = self._summary_count(post.get("comments"))
        views = None
        for candidate in (attachment.get("video_view_count"), attachment.get("video_views"),
                          post.get("video_view_count"), post.get("video_views")):
            try:
                if candidate is not None:
                    views = int(candidate)
                    break
            except (TypeError, ValueError):
                continue
        return VideoInfo(
            title=message.splitlines()[0][:200],
            description=message[:2000] or None,
            url=url,
            thumbnail_url=image.get("src"),
            creator_name=f"Facebook Page {page_id}",
            platform="facebook",
            published_at=created,
            view_count=views,
            like_count=likes,
            comment_count=comments,
            tags=[],
            category="other",
            source_metadata={
                "provider": self.provider_name,
                "post_id": post.get("id"),
                "page_id": page_id,
                "attachment_type": attachment.get("media_type") or attachment.get("type"),
                "is_video": True,
                "metrics_source": "facebook_graph_api",
                "view_count_source": "facebook_graph_api" if views is not None else None,
                "like_count_source": "facebook_graph_api" if likes is not None else None,
                "comment_count_source": "facebook_graph_api" if comments is not None else None,
            },
        )

    @staticmethod
    def _summary_count(connection: Any) -> Optional[int]:
        if not isinstance(connection, dict):
            return None
        summary = connection.get("summary") or {}
        value = summary.get("total_count")
        try:
            return int(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        return None

    async def validate_video(self, video_url: str) -> bool:
        return "facebook.com/" in video_url or "fb.watch/" in video_url


def register_facebook_provider(registry, config: Optional[Dict[str, Any]] = None):
    config = config or {}
    registry.register_provider("facebook", FacebookProvider(config.get("facebook", {})))
