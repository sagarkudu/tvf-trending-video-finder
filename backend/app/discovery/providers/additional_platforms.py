"""Discovery integrations for Dailymotion, Vimeo, X, Pinterest and LinkedIn.

Official APIs are used when configured. Public search-index discovery is a
best-effort fallback and is explicitly labelled as indexed, not real-time.
"""
from __future__ import annotations

import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from bs4 import BeautifulSoup

from app.discovery.base.provider import VideoProvider
from app.models.source_provider_models import ProviderResult, VideoInfo

logger = logging.getLogger(__name__)


class IndexedPlatformProvider(VideoProvider):
    PLATFORM = ""
    DISPLAY = ""
    DOMAINS: tuple[str, ...] = ()
    PATH_RE = re.compile(r".")
    CONTENT_TYPE = "video"

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        cfg = config or {}
        self.timeout = float(cfg.get("timeout", 20))
        self.max_results = int(cfg.get("max_results", 30))
        self.base_url = cfg.get("search_url", "https://html.duckduckgo.com/html/")
        self.api_token = cfg.get("api_token") or cfg.get("access_token") or os.getenv(self.token_env(), "")
        self.client_id = cfg.get("client_id") or os.getenv(self.client_id_env(), "") if self.client_id_env() else ""
        self.client_secret = cfg.get("client_secret") or os.getenv(self.client_secret_env(), "") if self.client_secret_env() else ""
        self.country_code = cfg.get("country_code", "US")

    @classmethod
    def token_env(cls) -> str:
        return ""

    @classmethod
    def client_id_env(cls) -> str:
        return ""

    @classmethod
    def client_secret_env(cls) -> str:
        return ""

    @property
    def provider_name(self) -> str:
        return self.PLATFORM

    @property
    def display_name(self) -> str:
        return self.DISPLAY

    def _matches(self, url: str) -> bool:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        if not any(host == domain or host.endswith("." + domain) for domain in self.DOMAINS):
            return False
        if self.PLATFORM == "dailymotion" and host == "dai.ly":
            return bool(parsed.path.strip("/"))
        if self.PLATFORM == "pinterest" and host == "pin.it":
            return bool(parsed.path.strip("/"))
        return bool(self.PATH_RE.search(parsed.path))

    @staticmethod
    def _unwrap(url: str) -> str:
        parsed = urlparse(url)
        if parsed.path.rstrip("/").endswith("/l"):
            target = parse_qs(parsed.query).get("uddg", [""])[0]
            return unquote(target) if target else url
        return url

    async def _indexed_search(self, query: str, limit: int) -> list[VideoInfo]:
        q = f'{query} ("video" OR "reel" OR "shorts") ' + " OR ".join(f"site:{d}" for d in self.DOMAINS)
        headers = {"User-Agent": "Mozilla/5.0 (compatible; TrendingVideoFinder/1.0)", "Accept-Language": "en-US,en;q=0.8"}
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True, headers=headers) as client:
            response = await client.get(self.base_url, params={"q": q})
            response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        out, seen = [], set()
        containers = soup.select(".result, .web-result, .results .result")
        if not containers:
            containers = soup.select("a.result__a[href]")
        for node in containers:
            anchor = node if getattr(node, "name", "") == "a" else node.select_one("a.result__a[href], a[href]")
            if not anchor:
                continue
            url = self._unwrap(anchor.get("href", ""))
            if not self._matches(url):
                continue
            url = url.split("#", 1)[0]
            if url in seen:
                continue
            seen.add(url)
            title_node = node.select_one("h2, h3, .result__title") if getattr(node, "name", "") != "a" else node
            title = title_node.get_text(" ", strip=True) if title_node else ""
            if not title:
                title = anchor.get_text(" ", strip=True)
            snippet = node.select_one(".result__snippet, .result__body, [class*='snippet']") if getattr(node, "name", "") != "a" else None
            image = node.select_one("img") if getattr(node, "name", "") != "a" else None
            thumb = image.get("src") or image.get("data-src") if image else None
            out.append(VideoInfo(
                title=(title or f"{self.DISPLAY} video")[:500],
                description=snippet.get_text(" ", strip=True) if snippet else None,
                url=url, thumbnail_url=thumb, platform=self.PLATFORM,
                tags=[self.PLATFORM, "indexed-public"],
                source_metadata={"provider": self.provider_name, "discovery_method": "public_search_index",
                    "data_access": "public_search_result", "engagement_metrics_verified": False,
                    "content_type": self.CONTENT_TYPE, "global_scope": True},
            ))
            if len(out) >= limit:
                break
        return out

    async def _api_search(self, query: str, limit: int) -> Optional[list[VideoInfo]]:
        return None

    async def discover_videos(self, query: Optional[str] = None, limit: int = 10) -> ProviderResult:
        term = (query or "trending viral videos").strip()
        limit = max(1, min(int(limit), self.max_results))
        try:
            videos = await self._api_search(term, limit)
            method = "official_api"
            if videos is None:
                videos = await self._indexed_search(term, limit)
                method = "public_search_index"
            for video in videos:
                video.source_metadata = {**(video.source_metadata or {}), "provider": self.provider_name,
                                         "discovery_method": method}
            return ProviderResult(success=True, provider_name=self.provider_name,
                                  videos=videos[:limit], total_found=len(videos[:limit]),
                                  error_message=None if videos else "No public matching video results were returned.")
        except httpx.HTTPStatusError as exc:
            message = f"{self.DISPLAY} HTTP {exc.response.status_code}: {exc.response.text[:250]}"
            logger.warning(message)
            return ProviderResult(success=False, provider_name=self.provider_name, error_message=message)
        except Exception as exc:
            logger.exception("%s discovery failed", self.provider_name)
            return ProviderResult(success=False, provider_name=self.provider_name, error_message=str(exc))

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        if not self._matches(video_url):
            return None
        return VideoInfo(title=f"{self.DISPLAY} video", url=video_url, platform=self.PLATFORM,
                         source_metadata={"provider": self.provider_name, "metadata_method": "url_only"})

    def get_source_information(self) -> Dict[str, Any]:
        info = super().get_source_information()
        info.update({"configured": bool(self.api_token), "discovery_method": "official_api_with_indexed_fallback",
                     "fallback_method": "public_search_index", "coverage_limitation":
                     "Indexed results depend on search-engine coverage and are not guaranteed complete or real-time."})
        return info


class DailymotionProvider(IndexedPlatformProvider):
    PLATFORM, DISPLAY = "dailymotion", "Dailymotion API / Public Index"
    DOMAINS = ("dailymotion.com", "dai.ly")
    PATH_RE = re.compile(r"/(video|embed/video)/", re.I)
    CONTENT_TYPE = "video"

    async def _api_search(self, query: str, limit: int) -> Optional[list[VideoInfo]]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get("https://api.dailymotion.com/videos", params={
                "search": query, "limit": limit,
                "fields": "id,title,description,url,thumbnail_360_url,owner.screenname,created_time,duration,views_total,likes_total,comments_total"
            })
            if response.status_code in (401, 403):
                if self.api_token:
                    response.raise_for_status()
                return None
            response.raise_for_status()
            data = response.json()
        result = []
        for item in data.get("list", []):
            if not item.get("url"):
                continue
            result.append(VideoInfo(title=item.get("title") or "Dailymotion video", description=item.get("description"),
                url=item["url"], thumbnail_url=item.get("thumbnail_360_url"), creator_name=item.get("owner.screenname"),
                platform="dailymotion", published_at=datetime.fromtimestamp(item["created_time"], timezone.utc) if item.get("created_time") else None,
                duration=item.get("duration"), view_count=item.get("views_total"), like_count=item.get("likes_total"),
                comment_count=item.get("comments_total"), source_metadata={"content_type": "video", "metrics_source": "dailymotion_api"}))
        return result


class VimeoProvider(IndexedPlatformProvider):
    PLATFORM, DISPLAY = "vimeo", "Vimeo API / Public Index"
    DOMAINS = ("vimeo.com",)
    PATH_RE = re.compile(r"/\d+")
    CONTENT_TYPE = "video"

    async def _api_search(self, query: str, limit: int) -> Optional[list[VideoInfo]]:
        if not self.api_token:
            return None
        async with httpx.AsyncClient(timeout=self.timeout, headers={"Authorization": f"Bearer {self.api_token}", "Accept": "application/vnd.vimeo.*+json;version=3.4"}) as client:
            response = await client.get("https://api.vimeo.com/videos", params={"query": query, "sort": "plays", "direction": "desc", "per_page": limit})
            response.raise_for_status()
            data = response.json()
        result = []
        for item in data.get("data", []):
            pictures = item.get("pictures", {}).get("sizes", [])
            result.append(VideoInfo(title=item.get("name") or "Vimeo video", description=item.get("description"),
                url=item.get("link") or "", thumbnail_url=pictures[-1].get("link") if pictures else None,
                creator_name=(item.get("user") or {}).get("name"), platform="vimeo",
                published_at=datetime.fromisoformat(item["created_time"].replace("Z", "+00:00")) if item.get("created_time") else None,
                duration=item.get("duration"), view_count=item.get("stats", {}).get("plays"),
                source_metadata={"content_type": "video", "metrics_source": "vimeo_api"}))
        return [v for v in result if v.url]


class XProvider(IndexedPlatformProvider):
    PLATFORM, DISPLAY = "x", "X (Twitter) API / Public Index"
    DOMAINS = ("x.com", "twitter.com")
    PATH_RE = re.compile(r"/status/\d+")
    CONTENT_TYPE = "video_post"
    @classmethod
    def token_env(cls): return "X_BEARER_TOKEN"

    async def _api_search(self, query: str, limit: int) -> Optional[list[VideoInfo]]:
        if not self.api_token:
            return None
        headers = {"Authorization": f"Bearer {self.api_token}"}
        params = {"query": f'({query}) has:videos -is:retweet', "max_results": max(10, min(100, limit)),
            "tweet.fields": "created_at,public_metrics,author_id,attachments", "expansions": "author_id,attachments.media_keys",
            "user.fields": "name,username", "media.fields": "type,url,preview_image_url,duration_ms,public_metrics"}
        async with httpx.AsyncClient(timeout=self.timeout, headers=headers) as client:
            response = await client.get("https://api.x.com/2/tweets/search/recent", params=params)
            response.raise_for_status()
            data = response.json()
        users = {u["id"]: u for u in data.get("includes", {}).get("users", [])}
        media = {m["media_key"]: m for m in data.get("includes", {}).get("media", [])}
        out = []
        for post in data.get("data", []):
            metrics = post.get("public_metrics", {})
            user = users.get(post.get("author_id"), {})
            keys = post.get("attachments", {}).get("media_keys", [])
            item = next((media[k] for k in keys if k in media), {})
            tweet_id = post.get("id")
            out.append(VideoInfo(title=(post.get("text") or "X video post")[:500], url=f'https://x.com/{user.get("username", "i")}/status/{tweet_id}',
                thumbnail_url=item.get("preview_image_url"), creator_name=user.get("name"), platform="x",
                published_at=datetime.fromisoformat(post["created_at"].replace("Z", "+00:00")) if post.get("created_at") else None,
                view_count=metrics.get("impression_count"), like_count=metrics.get("like_count"), comment_count=metrics.get("reply_count"),
                source_metadata={"content_type": "video_post", "media_type": item.get("type"), "metrics_source": "x_api"}))
        return out


class PinterestProvider(IndexedPlatformProvider):
    PLATFORM, DISPLAY = "pinterest", "Pinterest API / Public Index"
    DOMAINS = ("pinterest.com", "pin.it")
    PATH_RE = re.compile(r"/pin/")
    CONTENT_TYPE = "video_pin"
    @classmethod
    def token_env(cls): return "PINTEREST_ACCESS_TOKEN"

    async def _api_search(self, query: str, limit: int) -> Optional[list[VideoInfo]]:
        if not self.api_token:
            return None
        async with httpx.AsyncClient(timeout=self.timeout, headers={"Authorization": f"Bearer {self.api_token}"}) as client:
            response = await client.get("https://api.pinterest.com/v5/search/partner/pins", params={"term": query, "country_code": self.country_code, "limit": min(10, limit)})
            if response.status_code in (403, 404):
                # Pinterest search endpoint is beta/allowlisted; use index fallback only when access is unavailable.
                return None
            response.raise_for_status()
            data = response.json()
        out = []
        for item in data.get("items", []):
            media = item.get("media") or {}
            images = media.get("images") or {}
            thumb = next((v.get("url") for v in images.values() if isinstance(v, dict) and v.get("url")), None)
            pin_id = item.get("id")
            url = item.get("link") or (f"https://www.pinterest.com/pin/{pin_id}/" if pin_id else "")
            if url:
                out.append(VideoInfo(title=item.get("title") or "Pinterest Pin", description=item.get("description"),
                    url=url, thumbnail_url=thumb, platform="pinterest", creator_name=(item.get("user") or {}).get("username"),
                    source_metadata={"content_type": "video_pin", "metrics_source": "pinterest_api", "creative_type": item.get("creative_type")}))
        return out


class LinkedInProvider(IndexedPlatformProvider):
    PLATFORM, DISPLAY = "linkedin", "LinkedIn Public Video Index"
    DOMAINS = ("linkedin.com",)
    PATH_RE = re.compile(r"/(posts|feed/update|video)/")
    CONTENT_TYPE = "video_post"

    def get_source_information(self) -> Dict[str, Any]:
        info = super().get_source_information()
        info.update({"configured": True, "discovery_method": "public_search_index",
            "coverage_limitation": "LinkedIn does not provide unrestricted global public-post search to ordinary developer apps. Indexed public video posts only; not a complete or real-time feed."})
        return info


def register_additional_platform_providers(registry, config: Optional[Dict[str, Any]] = None):
    cfg = config or {}
    for name, cls in (("dailymotion", DailymotionProvider), ("vimeo", VimeoProvider),
                      ("x", XProvider), ("pinterest", PinterestProvider), ("linkedin", LinkedInProvider)):
        registry.register_provider(name, cls(cfg.get(name, {})))
