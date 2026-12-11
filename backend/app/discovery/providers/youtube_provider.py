"""YouTube Discovery Provider - Official YouTube Data API v3 integration."""

import asyncio
import logging
import os
from typing import List, Optional, Dict, Any
from datetime import datetime
from urllib.parse import urljoin, urlparse, parse_qs

import httpx

from app.discovery.base.provider import VideoProvider
from app.models.source_provider_models import VideoInfo, ProviderResult

logger = logging.getLogger(__name__)


class YouTubeProvider(VideoProvider):
    """
    Discovers videos using YouTube Data API v3.

    Requires: YOUTUBE_API_KEY in config or environment
    Docs: https://developers.google.com/youtube/v3
    """

    BASE_URL = "https://www.googleapis.com/youtube/v3"

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(config)
        self.api_key = config.get("api_key") or os.getenv("YOUTUBE_API_KEY")
        self.timeout = config.get("timeout", 12) if config else 12
        self.request_timeout_seconds = 14
        self.max_results = config.get("max_results", 20) if config else 20
        self.region_code = config.get("region_code", "US") if config else "US"

        # Predefined search queries for trending discovery
        self.trending_queries = config.get("trending_queries", [
            "trending", "viral", "popular", "most viewed", "breaking",
            "latest", "hot", "top videos", "this week", "today"
        ]) if config else [
            "trending", "viral", "popular", "most viewed", "breaking",
            "latest", "hot", "top videos", "this week", "today"
        ]

        # Categories to explore
        self.category_ids = config.get("category_ids", [
            "10", "17", "20", "22", "23", "24", "25", "26", "27", "28", "29"
        ]) if config else [
            "10",  # Music
            "17",  # Sports
            "20",  # Gaming
            "22",  # People & Blogs
            "23",  # Comedy
            "24",  # Entertainment
            "25",  # News & Politics
            "26",  # Howto & Style
            "27",  # Education
            "28",  # Science & Technology
            "29",  # Nonprofits & Activism
        ]

    @property
    def provider_name(self) -> str:
        return "youtube"

    @property
    def display_name(self) -> str:
        return "YouTube Data API v3"

    async def discover_videos(
        self,
        query: Optional[str] = None,
        limit: int = 10
    ) -> ProviderResult:
        """Discover videos from YouTube using Data API v3."""
        if not self.api_key:
            return ProviderResult(
                success=False,
                provider_name=self.provider_name,
                error_message="YouTube API key not configured",
            )

        videos = []
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                if query and query.strip():
                    response = await client.get(
                        f"{self.BASE_URL}/search",
                        params={"part": "snippet", "q": query.strip(), "type": "video",
                               "order": "viewCount", "maxResults": min(limit, 50),
                               "regionCode": self.region_code, "key": self.api_key},
                    )
                    response.raise_for_status()
                    ids = [item.get("id", {}).get("videoId") for item in response.json().get("items", [])]
                    regular_videos = await self._fetch_video_details(client, [video_id for video_id in ids if video_id])
                    # Shorts are a distinct discovery pass: the videos.list mostPopular
                    # endpoint does not reliably surface them, and search.list returns
                    # watch IDs which must be classified after duration lookup.
                    short_videos = await self._fetch_shorts(client, limit, query=query)
                    videos = self._mix_regular_and_shorts(regular_videos, short_videos, limit)
                else:
                    regular_videos = await self._fetch_most_popular(client, limit)
                    short_videos = await self._fetch_shorts(client, limit)
                    videos = self._mix_regular_and_shorts(regular_videos, short_videos, limit)
        except httpx.HTTPStatusError as exc:
            logger.error("YouTube API returned %s: %s", exc.response.status_code, exc.response.text[:500])
            return ProviderResult(success=False, provider_name=self.provider_name,
                                  error_message=f"YouTube API HTTP {exc.response.status_code}: {exc.response.text[:300]}")
        except Exception as exc:
            logger.exception("YouTube discovery failed")
            return ProviderResult(success=False, provider_name=self.provider_name, error_message=str(exc))

        unique_videos = self._deduplicate_videos(videos)
        final_videos = unique_videos[:limit]
        return ProviderResult(success=bool(final_videos), provider_name=self.provider_name,
                              videos=final_videos, total_found=len(final_videos),
                              error_message=None if final_videos else "YouTube returned no matching videos.")

    @staticmethod
    def extract_video_id(video: VideoInfo) -> Optional[str]:
        """Extract a YouTube video ID from common permalink formats."""
        metadata_id = (video.source_metadata or {}).get("video_id")
        if isinstance(metadata_id, str) and metadata_id.strip():
            return metadata_id.strip()
        try:
            parsed = urlparse(video.url)
            host = (parsed.hostname or "").lower().removeprefix("www.")
            if host == "youtu.be":
                return parsed.path.strip("/").split("/")[0] or None
            if host not in {"youtube.com", "m.youtube.com", "music.youtube.com"}:
                return None
            query_id = parse_qs(parsed.query).get("v", [None])[0]
            if query_id:
                return query_id
            parts = [part for part in parsed.path.split("/") if part]
            if len(parts) >= 2 and parts[0] in {"shorts", "embed", "live", "v"}:
                return parts[1]
        except (TypeError, ValueError):
            return None
        return None

    async def enrich_external_youtube_videos(self, videos: List[VideoInfo]) -> int:
        """Backfill official YouTube counters for videos discovered via RSS/search.

        This is a single batched videos.list request (up to 50 IDs), avoiding the
        common case where RSS contributes a YouTube URL but no engagement stats.
        Metrics omitted by YouTube remain None; the method never fabricates them.
        """
        if not self.api_key or not videos:
            return 0
        targets = []
        ids = []
        for video in videos:
            if str(video.platform or "").lower() != "youtube":
                continue
            metadata = video.source_metadata or {}
            provider = str(metadata.get("provider") or "").lower()
            if provider == "youtube" or metadata.get("metrics_source") == "youtube_data_api":
                continue
            if all(value is not None for value in (video.view_count, video.like_count, video.comment_count)):
                continue
            video_id = self.extract_video_id(video)
            if video_id:
                targets.append((video, video_id))
                ids.append(video_id)
        ids = list(dict.fromkeys(ids))[:50]
        if not ids:
            return 0

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                details = await self._fetch_video_details(client, ids)
        except Exception as exc:
            logger.warning("YouTube metadata enrichment failed: %s", exc)
            return 0

        details_by_id = {
            str((detail.source_metadata or {}).get("video_id")): detail
            for detail in details
            if (detail.source_metadata or {}).get("video_id")
        }
        enriched = 0
        for video, video_id in targets:
            detail = details_by_id.get(video_id)
            if detail is None:
                continue
            changed = False
            for field in ("view_count", "like_count", "comment_count", "thumbnail_url", "published_at", "duration"):
                if getattr(video, field, None) is None and getattr(detail, field, None) is not None:
                    setattr(video, field, getattr(detail, field))
                    changed = True
            if changed:
                metadata = dict(video.source_metadata or {})
                detail_metadata = detail.source_metadata or {}
                metadata["metadata_enriched_by"] = "youtube_data_api"
                metadata["youtube_video_id"] = video_id
                metadata["youtube_api_statistics"] = detail_metadata.get("statistics", {})
                for source_key in (
                    "view_count_source", "like_count_source", "comment_count_source",
                    "published_at_source", "published_at_precision", "publication_date_verified",
                ):
                    if detail_metadata.get(source_key):
                        metadata[source_key] = detail_metadata[source_key]
                metadata["metrics_source"] = "youtube_data_api"
                video.source_metadata = metadata
                enriched += 1
        logger.info("YouTube Data API enriched %s/%s external YouTube discovery results", enriched, len(targets))
        return enriched

    def _mix_regular_and_shorts(
        self, regular_videos: List[VideoInfo], short_videos: List[VideoInfo], limit: int
    ) -> List[VideoInfo]:
        """Keep Shorts visible in the shared feed without starving regular videos."""
        short_quota = (limit + 1) // 2
        regular_quota = limit // 2
        selected = short_videos[:short_quota] + regular_videos[:regular_quota]
        if len(selected) < limit:
            selected.extend(short_videos[short_quota:])
            selected.extend(regular_videos[regular_quota:])
        return self._deduplicate_videos(selected)[:limit]

    async def _fetch_most_popular(self, client: httpx.AsyncClient, limit: int) -> List[VideoInfo]:
        """Fetch most popular/trending videos."""
        videos = []

        try:
            response = await client.get(
                f"{self.BASE_URL}/videos",
                params={
                    "part": "snippet,statistics,contentDetails",
                    "chart": "mostPopular",
                    "regionCode": self.region_code,
                    "maxResults": min(limit, 50),
                    "key": self.api_key,
                }
            )

            if response.status_code != 200:
                logger.warning(f"YouTube API error: {response.status_code} - {response.text}")
                return []

            data = response.json()
            for item in data.get("items", []):
                video = self._parse_video_item(item)
                if video:
                    videos.append(video)

        except Exception as e:
            logger.error(f"Failed to fetch most popular: {e}")

        return videos

    async def _fetch_shorts(
        self, client: httpx.AsyncClient, limit: int, query: Optional[str] = None
    ) -> List[VideoInfo]:
        """Discover YouTube Shorts separately from the standard trending chart.

        YouTube Data API does not expose a dedicated Shorts endpoint or an
        orientation flag. Search is constrained to short-form videos and the
        returned duration is checked against the current 3-minute Shorts limit.
        """
        search_term = f"{query.strip()} shorts" if query and query.strip() else "YouTube Shorts trending viral"
        try:
            response = await client.get(
                f"{self.BASE_URL}/search",
                params={
                    "part": "snippet", "q": search_term, "type": "video",
                    "videoDuration": "short", "order": "viewCount",
                    "regionCode": self.region_code, "maxResults": min(limit, 50),
                    "key": self.api_key,
                },
            )
            response.raise_for_status()
            ids = [item.get("id", {}).get("videoId") for item in response.json().get("items", [])]
            details = await self._fetch_video_details(client, [value for value in ids if value])
            shorts = []
            for video in details:
                # The API's "short" bucket is up to 4 minutes; current Shorts
                # eligibility is at most 3 minutes. Exclude longer videos.
                if video.duration is None or video.duration > 180:
                    continue
                video_id = (video.source_metadata or {}).get("video_id")
                if not video_id:
                    continue
                video.url = f"https://www.youtube.com/shorts/{video_id}"
                video.source_metadata.update({
                    "content_type": "short", "media_type": "SHORT",
                    "is_short": True, "shorts_discovery": "youtube_data_api_search",
                })
                video.tags = list(dict.fromkeys((video.tags or []) + ["shorts", "youtube-shorts"]))
                shorts.append(video)
            return shorts
        except httpx.HTTPStatusError as exc:
            logger.warning("YouTube Shorts search failed (%s): %s", exc.response.status_code, exc.response.text[:300])
            return []
        except Exception as exc:
            logger.warning("YouTube Shorts discovery failed: %s", exc)
            return []

    async def _search_by_queries(self, client: httpx.AsyncClient, limit: int) -> List[VideoInfo]:
        """Search videos by trending queries."""
        videos = []
        queries = self.trending_queries[:5]  # Limit queries

        for query in queries:
            if len(videos) >= limit:
                break

            try:
                response = await client.get(
                    f"{self.BASE_URL}/search",
                    params={
                        "part": "snippet",
                        "q": query,
                        "type": "video",
                        "order": "viewCount",
                        "maxResults": min(10, limit - len(videos)),
                        "key": self.api_key,
                    }
                )

                if response.status_code != 200:
                    continue

                data = response.json()
                video_ids = [item["id"]["videoId"] for item in data.get("items", []) if item["id"].get("videoId")]

                if video_ids:
                    # Get detailed info for found videos
                    detail_videos = await self._fetch_video_details(client, video_ids)
                    videos.extend(detail_videos)

            except Exception as e:
                logger.error(f"Search query '{query}' failed: {e}")
                continue

        return videos

    async def _fetch_by_categories(self, client: httpx.AsyncClient, limit: int) -> List[VideoInfo]:
        """Fetch popular videos by category."""
        videos = []

        for cat_id in self.category_ids[:5]:
            if len(videos) >= limit:
                break

            try:
                response = await client.get(
                    f"{self.BASE_URL}/videos",
                    params={
                        "part": "snippet,statistics,contentDetails",
                        "chart": "mostPopular",
                        "regionCode": self.region_code,
                        "videoCategoryId": cat_id,
                        "maxResults": min(10, limit - len(videos)),
                        "key": self.api_key,
                    }
                )

                if response.status_code != 200:
                    continue

                data = response.json()
                for item in data.get("items", []):
                    video = self._parse_video_item(item)
                    if video:
                        videos.append(video)

            except Exception as e:
                logger.error(f"Category {cat_id} fetch failed: {e}")
                continue

        return videos

    async def _fetch_video_details(self, client: httpx.AsyncClient, video_ids: List[str]) -> List[VideoInfo]:
        """Fetch detailed video info for multiple video IDs."""
        if not video_ids:
            return []

        try:
            response = await client.get(
                f"{self.BASE_URL}/videos",
                params={
                    "part": "snippet,statistics,contentDetails",
                    "id": ",".join(video_ids[:50]),
                    "key": self.api_key,
                }
            )

            if response.status_code != 200:
                return []

            data = response.json()
            videos = []
            for item in data.get("items", []):
                video = self._parse_video_item(item)
                if video:
                    videos.append(video)
            return videos

        except Exception as e:
            logger.error(f"Video details fetch failed: {e}")
            return []

    def _parse_video_item(self, item: Dict) -> Optional[VideoInfo]:
        """Parse YouTube API video item into VideoInfo."""
        try:
            snippet = item.get("snippet", {})
            statistics = item.get("statistics", {})
            content_details = item.get("contentDetails", {})
            video_id = item.get("id")

            if isinstance(video_id, dict):
                video_id = video_id.get("videoId")

            if not video_id:
                return None

            # Parse duration (ISO 8601 format like PT1H30M15S)
            duration = self._parse_duration(content_details.get("duration"))

            # Parse published date
            published_at = None
            if snippet.get("publishedAt"):
                try:
                    published_at = datetime.fromisoformat(snippet["publishedAt"].replace("Z", "+00:00"))
                except Exception:
                    pass

            # Get thumbnail (prefer maxres, then high, then medium)
            thumbnails = snippet.get("thumbnails", {})
            thumbnail = (
                thumbnails.get("maxres", {}).get("url") or
                thumbnails.get("high", {}).get("url") or
                thumbnails.get("medium", {}).get("url") or
                thumbnails.get("default", {}).get("url")
            )

            return VideoInfo(
                title=snippet.get("title", "Untitled"),
                description=snippet.get("description", "")[:500] if snippet.get("description") else None,
                url=f"https://www.youtube.com/watch?v={video_id}",
                thumbnail_url=thumbnail,
                creator_name=snippet.get("channelTitle"),
                platform="youtube",
                published_at=published_at,
                duration=duration,
                view_count=int(statistics.get("viewCount")) if statistics.get("viewCount") is not None else None,
                like_count=int(statistics.get("likeCount")) if statistics.get("likeCount") is not None else None,
                comment_count=int(statistics.get("commentCount")) if statistics.get("commentCount") is not None else None,
                tags=snippet.get("tags", []),
                category=self._map_category(snippet.get("categoryId")),
                source_metadata={
                    "provider": self.provider_name,
                    "video_id": video_id,
                    "channel_id": snippet.get("channelId"),
                    "category_id": snippet.get("categoryId"),
                    "live_broadcast_content": snippet.get("liveBroadcastContent"),
                    "statistics": statistics,
                    "published_at_source": "youtube_data_api" if published_at is not None else None,
                    "published_at_precision": "exact" if published_at is not None else None,
                    "publication_date_verified": published_at is not None,
                    "metrics_source": "youtube_data_api",
                    "view_count_source": "youtube_data_api" if statistics.get("viewCount") is not None else None,
                    "like_count_source": "youtube_data_api" if statistics.get("likeCount") is not None else None,
                    "comment_count_source": "youtube_data_api" if statistics.get("commentCount") is not None else None,
                }
            )
        except Exception as e:
            logger.error(f"Failed to parse video item: {e}")
            return None

    def _parse_duration(self, duration_str: Optional[str]) -> Optional[int]:
        """Parse ISO 8601 duration to seconds."""
        if not duration_str:
            return None

        import re
        # PT1H30M15S format
        hours = 0
        minutes = 0
        seconds = 0

        h_match = re.search(r'(\d+)H', duration_str)
        if h_match:
            hours = int(h_match.group(1))

        m_match = re.search(r'(\d+)M', duration_str)
        if m_match:
            minutes = int(m_match.group(1))

        s_match = re.search(r'(\d+)S', duration_str)
        if s_match:
            seconds = int(s_match.group(1))

        return hours * 3600 + minutes * 60 + seconds

    def _map_category(self, category_id: Optional[str]) -> str:
        """Map YouTube category ID to our category names."""
        category_map = {
            "1": "music",
            "2": "entertainment",
            "10": "music",
            "15": "news",
            "17": "sports",
            "19": "travel",
            "20": "gaming",
            "22": "lifestyle",
            "23": "comedy",
            "24": "entertainment",
            "25": "news",
            "26": "lifestyle",
            "27": "education",
            "28": "technology",
            "29": "other",
        }
        return category_map.get(category_id or "", "other")

    def _deduplicate_videos(self, videos: List[VideoInfo]) -> List[VideoInfo]:
        """Remove duplicate videos based on YouTube video ID."""
        positions = {}
        unique = []
        for video in videos:
            video_id = video.source_metadata.get("video_id") if video.source_metadata else None
            key = video_id or video.url
            if key not in positions:
                positions[key] = len(unique)
                unique.append(video)
                continue
            # If the same ID appears in both the popular chart and Shorts search,
            # preserve the Shorts permalink and its explicit content classification.
            if (video.source_metadata or {}).get("is_short"):
                unique[positions[key]] = video
        return unique

    async def fetch_video_metadata(self, video_url: str) -> Optional[VideoInfo]:
        """Fetch detailed metadata for a specific YouTube video."""
        if not self.api_key:
            return None

        # Extract video ID from URL
        import re
        patterns = [
            r'(?:youtube\.com/watch\?v=|youtu\.be/)([a-zA-Z0-9_-]{11})',
            r'youtube\.com/embed/([a-zA-Z0-9_-]{11})',
        ]
        video_id = None
        for pattern in patterns:
            match = re.search(pattern, video_url)
            if match:
                video_id = match.group(1)
                break

        if not video_id:
            return None

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.BASE_URL}/videos",
                    params={
                        "part": "snippet,statistics,contentDetails",
                        "id": video_id,
                        "key": self.api_key,
                    }
                )

                if response.status_code != 200:
                    return None

                data = response.json()
                items = data.get("items", [])
                if not items:
                    return None

                return self._parse_video_item(items[0])

        except Exception as e:
            logger.error(f"Failed to fetch YouTube video metadata: {e}")
            return None

    async def validate_video(self, video_url: str) -> bool:
        """Validate YouTube video accessibility."""
        if not self.api_key:
            return False

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                video_id = self._extract_video_id(video_url)
                if not video_id:
                    return False

                response = await client.get(
                    f"{self.BASE_URL}/videos",
                    params={
                        "part": "status",
                        "id": video_id,
                        "key": self.api_key,
                    }
                )

                if response.status_code != 200:
                    return False

                data = response.json()
                items = data.get("items", [])
                if not items:
                    return False

                status = items[0].get("status", {})
                # Check if video is embeddable and not private/removed
                return (
                    status.get("embeddable", True) and
                    status.get("uploadStatus") == "processed" and
                    status.get("privacyStatus") == "public"
                )

        except Exception:
            return False

    def _extract_video_id(self, url: str) -> Optional[str]:
        """Extract YouTube video ID from URL."""
        import re
        patterns = [
            r'(?:youtube\.com/watch\?v=|youtu\.be/)([a-zA-Z0-9_-]{11})',
            r'youtube\.com/embed/([a-zA-Z0-9_-]{11})',
        ]
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None

    async def fetch_engagement_metrics(self, video_url: str) -> Optional[Dict[str, int]]:
        """Fetch engagement metrics for a YouTube video."""
        if not self.api_key:
            return None

        video_id = self._extract_video_id(video_url)
        if not video_id:
            return None

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.BASE_URL}/videos",
                    params={
                        "part": "statistics",
                        "id": video_id,
                        "key": self.api_key,
                    }
                )

                if response.status_code != 200:
                    return None

                data = response.json()
                stats = data.get("items", [{}])[0].get("statistics", {})

                return {
                    "view_count": int(stats.get("viewCount", 0)),
                    "like_count": int(stats.get("likeCount", 0)),
                    "comment_count": int(stats.get("commentCount", 0)),
                    # share_count not available via API
                }

        except Exception as e:
            logger.error(f"Failed to fetch YouTube metrics: {e}")
            return None


def register_youtube_provider(registry, config: Optional[Dict[str, Any]] = None):
    """Register YouTube provider with the registry."""
    config = config or {}
    provider = YouTubeProvider(config.get("youtube", {}))
    registry.register_provider("youtube", provider)
    logger.info("YouTube Data API provider registered")