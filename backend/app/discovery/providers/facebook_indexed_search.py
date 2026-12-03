"""Global Facebook video discovery via publicly indexed search results.

This provider queries DuckDuckGo's public HTML search interface for indexed
Facebook Watch, Reel, video-post and fb.watch URLs. It does not crawl Facebook,
call Meta Graph API, bypass authentication, or claim complete/global feed access.
"""
import logging
import re
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, unquote, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup

from app.discovery.providers.search_engine import SearchEngineProvider
from app.models.source_provider_models import ProviderResult, VideoInfo

logger = logging.getLogger(__name__)


class FacebookIndexedSearchProvider(SearchEngineProvider):
    """Find public Facebook video URLs present in a search-engine index."""

    SEARCH_PATTERNS = (
        'site:facebook.com/watch',
        'site:facebook.com/reel',
        'site:fb.watch',
    )
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    ]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config or {})
        config = config or {}
        self.timeout = config.get("timeout", 7)
        self.request_timeout_seconds = 9
        self.max_results = config.get("max_results", 30)
        self.own_page_ids = {str(value) for value in (config.get("own_page_ids") or [])}
        self.base_url = config.get("base_url", "https://html.duckduckgo.com/html/")
        # Indexed search is disabled by default due to DDG blocking bot requests
        # Public indexed discovery is enabled by default; set enabled=false to opt out.
        enabled = config.get("enabled", True) if config else True
        self.is_active = enabled

    @property
    def provider_name(self) -> str:
        return "facebook_indexed"

    @property
    def display_name(self) -> str:
        return "Facebook Public Search Index (Global)"

    def get_source_information(self) -> Dict[str, Any]:
        info = super().get_source_information()
        info.update({
            "configured": True,
            "connection_state": "indexed_search_available",
            "discovery_scope": "Worldwide publicly indexed Facebook video URLs",
            "discovery_method": "public_search_index",
            "requires_page_ids": False,
            "requires_facebook_access_token": False,
            "coverage_limitation": (
                "Search-index coverage only. Results depend on search-engine indexing; "
                "this is not a complete Facebook feed and is not guaranteed real-time."
            ),
        })
        return info

    @staticmethod
    def _unwrap_result_url(href: str) -> str:
        """Unwrap DuckDuckGo redirect links without requesting their destination."""
        if not href:
            return ""
        parsed = urlparse(href)
        if parsed.path.rstrip("/").endswith("/l"):
            target = parse_qs(parsed.query).get("uddg", [""])[0]
            if target:
                return unquote(target)
        return href

    @staticmethod
    def _canonical_url(url: str) -> str:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        # Remove tracking query parameters but preserve Facebook watch video IDs.
        query = ""
        if parsed.path.rstrip("/").lower() == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
            if video_id:
                query = f"v={video_id}"
        return urlunparse(("https", host, parsed.path.rstrip("/"), "", query, ""))

    def _is_facebook_video_url(self, url: str) -> bool:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        path = parsed.path.lower()
        if host == "fb.watch":
            return bool(path.strip("/"))
        if host not in {"facebook.com", "m.facebook.com", "web.facebook.com"}:
            return False
        return bool(
            re.match(r"^/(watch|reel|reels)(/|$)", path)
            or re.search(r"/videos?/\d+(?:/|$)", path)
            or re.match(r"^/share/v/[^/]+", path)
        )

    @staticmethod
    def _result_items(soup: BeautifulSoup):
        """Yield result title, URL and snippet across common DDG HTML layouts."""
        seen = set()
        for container in soup.select(".result, .results .result, .web-result"):
            anchor = container.select_one("a.result__a[href], a[href]")
            if not anchor:
                continue
            href = anchor.get("href", "")
            title_node = container.select_one(".result__title, h2, h3") or anchor
            title = title_node.get_text(" ", strip=True)
            snippet_node = container.select_one(".result__snippet, .result__body, [class*='snippet']")
            snippet = snippet_node.get_text(" ", strip=True) if snippet_node else ""
            key = (href, title)
            if href and key not in seen:
                seen.add(key)
                yield title, href, snippet

        # Fallback for markup variants where DDG result containers change.
        if not seen:
            for anchor in soup.select("a.result__a[href], a[data-testid='result-title-a'][href]"):
                href = anchor.get("href", "")
                title = anchor.get_text(" ", strip=True)
                if href and title:
                    yield title, href, ""

    async def discover_videos(self, query: Optional[str] = None, limit: int = 10) -> ProviderResult:
        term = (query or "trending viral video").strip()
        limit = max(1, min(int(limit), self.max_results))
        videos = []
        seen = set()
        queries = [f'{term} {pattern}' for pattern in self.SEARCH_PATTERNS]
        queries.append(f'{term} Facebook video Watch Reel')

        base_headers = {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.8",
        }

        async def fetch_query(search_query: str, ua: str) -> bool:
            """Fetch and parse one search query. Returns True if videos found."""
            headers = {**base_headers, "User-Agent": ua}
            try:
                async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True, headers=headers) as client:
                    response = await client.get(self.base_url, params={"q": search_query})
                    if response.status_code != 200:
                        logger.debug("FB indexed search HTTP %s for query: %s", response.status_code, search_query)
                        return False
                    if not response.text.strip():
                        return False

                    soup = BeautifulSoup(response.text, "html.parser")
                    for title, raw_url, description in self._result_items(soup):
                        url = self._canonical_url(self._unwrap_result_url(raw_url))
                        if not self._is_facebook_video_url(url):
                            continue
                        # Never classify the operator's own Page uploads as global trends.
                        searchable = f"{url} {title} {description}".lower()
                        if any(page_id and page_id in searchable for page_id in self.own_page_ids):
                            continue
                        key = url.lower()
                        if key in seen:
                            continue
                        seen.add(key)
                        clean_title = title.strip() or "Facebook video"
                        videos.append(VideoInfo(
                            title=clean_title[:500],
                            description=description or None,
                            url=url,
                            platform="facebook",
                            tags=["facebook", "indexed-public"],
                            category=self._guess_category(clean_title, description),
                            source_metadata={
                                "provider": self.provider_name,
                                "discovery_method": "public_search_index",
                                "data_access": "public_search_result",
                                "global_scope": True,
                                "region_scope": "world",
                                "search_query": search_query,
                                "engagement_metrics_verified": False,
                                "facebook_graph_api_verified": False,
                            },
                        ))
                        return True  # Found at least one video
            except httpx.TimeoutException:
                return False
            except httpx.HTTPError as exc:
                logger.debug("FB indexed search request failed with %s: %s", type(exc).__name__, exc)
                return False
            except Exception as exc:
                logger.debug("FB indexed search parsing error: %s", exc)
                return False
            return False

        # One bounded pass is enough; retrying every query with multiple user
        # agents caused long stalls and repeated duplicate index requests.
        for search_query, ua in zip(queries, self.USER_AGENTS):
            if await fetch_query(search_query, ua):
                break
            if len(videos) >= limit:
                break

        return ProviderResult(
            success=True,
            provider_name=self.provider_name,
            videos=videos,
            total_found=len(videos),
            error_message=None if videos else (
                "No public Facebook video URLs found. DuckDuckGo may be blocking automated requests."
            ),
        )

    async def fetch_video_metadata(self, video_url: str):
        # Never fetch Facebook destinations; only use metadata returned by search.
        return None

    async def validate_video(self, video_url: str) -> bool:
        return self._is_facebook_video_url(video_url)


def register_facebook_indexed_search_provider(registry, config: Optional[Dict[str, Any]] = None):
    config = config or {}
    registry.register_provider(
        "facebook_indexed",
        FacebookIndexedSearchProvider(config.get("facebook_indexed", {})),
    )
