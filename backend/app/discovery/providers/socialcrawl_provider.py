"""SocialCrawl public social-search adapter for Facebook and Instagram.

This is a supplemental discovery source; YouTube remains on the official Data API.
"""
import logging
import os
import asyncio
import uuid
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

import httpx

from app.discovery.base.provider import VideoProvider, ProviderResult
from app.models.source_provider_models import VideoInfo

logger = logging.getLogger(__name__)


def _first(mapping, *keys):
    for key in keys:
        value = mapping.get(key) if isinstance(mapping, dict) else None
        if value not in (None, ""):
            return value
    return None


def _coalesce(*values):
    for value in values:
        if value is not None and value != "":
            return value
    return None


def _parse_date(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _infer_category(post, computed=None):
    """Prefer SocialCrawl's computed category; otherwise use a conservative text classifier."""
    computed = computed if isinstance(computed, dict) else {}
    raw = str(_first(computed, "content_category", "category") or "").strip().lower().replace(" ", "_")
    aliases = {
        "artificial_intelligence": "technology", "ai": "technology", "tech": "technology",
        "film_tv": "entertainment", "movies": "movies", "movie": "movies", "celebrity": "entertainment",
        "health_fitness": "health_and_fitness", "fitness": "health_and_fitness",
        "sports": "sports", "gaming": "gaming", "education": "education",
        "finance": "finance", "business": "business", "music": "music",
        "news": "news", "comedy": "comedy", "travel": "travel", "food": "food",
        "lifestyle": "lifestyle", "technology": "technology", "entertainment": "entertainment",
        "other": "other",
    }
    if raw in aliases:
        return aliases[raw]
    content = post.get("content") if isinstance(post.get("content"), dict) else {}
    text = " ".join(str(v or "") for v in (
        _first(post, "title", "caption", "text"), _first(content, "text", "caption"),
        post.get("description"), " ".join(post.get("hashtags", []) if isinstance(post.get("hashtags"), list) else [])
    )).lower()
    rules = [
        ("gaming", ("gaming", "gameplay", "gta", "minecraft", "pubg", "valorant")),
        ("sports", ("cricket", "football", "soccer", "nba", "match", "goal", "ipl")),
        ("music", ("song", "music", "singer", "concert", "cover", "album")),
        ("movies", ("movie", "film", "trailer", "cinema", "box office", "actor", "actress")),
        ("entertainment", ("celebrity", "series", "netflix", "tv show", "entertainment")),
        ("comedy", ("funny", "comedy", "meme", "prank", "joke", "laugh")),
        ("education", ("tutorial", "learn", "lesson", "explained", "course", "how to")),
        ("finance", ("stock", "trading", "invest", "finance", "crypto", "market")),
        ("technology", ("technology", "tech", "ai", "software", "coding", "phone", "app")),
        ("food", ("recipe", "food", "cooking", "restaurant", "chef")),
        ("travel", ("travel", "trip", "hotel", "tourism", "destination")),
        ("health_and_fitness", ("workout", "fitness", "gym", "health", "exercise")),
        ("news", ("news", "breaking", "politics", "election", "report")),
        ("lifestyle", ("fashion", "beauty", "skincare", "daily routine", "lifestyle")),
    ]
    for category, words in rules:
        if any(word in text for word in words):
            return category
    return "other"


def _row_bucket(platform, post, endpoint):
    """Classify a SocialCrawl row using its endpoint contract and media fields."""
    if not isinstance(post, dict):
        return None
    content = post.get("content") if isinstance(post.get("content"), dict) else {}
    media = post.get("media") if isinstance(post.get("media"), dict) else {}
    ext = post.get("ext") if isinstance(post.get("ext"), dict) else {}
    url = str(_first(post, "url", "permalink", "link") or "").lower()
    media_type = str(_first(post, "media_type", "type", "content_type") or
                     _first(media, "type", "media_type") or ext.get("media_type") or ext.get("post_type") or "").lower()
    is_reel = ("reel" in media_type or "short" in media_type or
               "/reel/" in url or "/reels/" in url)
    media_urls = content.get("media_urls")
    media_url_text = " ".join(media_urls) if isinstance(media_urls, list) else str(media_urls or "")
    video_evidence = (is_reel or "video" in media_type or
                      bool(_first(media, "video_url", "video", "playable_url")) or
                      bool(_first(post, "video_url", "video_duration", "video_views")) or
                      bool(_first(ext, "play_count", "video_url", "duration")) or
                      bool(content.get("duration_seconds")) or
                      ".mp4" in media_url_text.lower() or
                      (platform == "facebook" and endpoint == "search/videos"))
    if platform == "instagram" and endpoint in {"reels/trending", "search/reels"}:
        is_reel = True
        video_evidence = True
    if not video_evidence:
        return None
    return "reel" if is_reel else "video"



class SocialCrawlProvider(VideoProvider):
    """Discover public Instagram trends and Facebook video search results.

    Instagram has a dedicated trending-Reels endpoint. Facebook's documented
    API has no global trending feed, so Facebook discovery uses ranked public
    video search and labels the result as search-derived rather than global
    platform trending.
    """

    # Facebook search p99 is ~35s and Instagram trending p99 is ~24s.
    # Calls run concurrently; the orchestration layer allows up to 110s.
    request_timeout_seconds = 109

    def __init__(self, config=None):
        super().__init__(config)
        self.api_key = (self.config.get("api_key") or os.getenv("SOCIALCRAWL_API_KEY", "")).strip()
        self.base_url = (self.config.get("base_url") or "https://www.socialcrawl.dev/v1").rstrip("/")
        self.timeout = float(self.config.get("timeout", 36))
        self.max_results = int(self.config.get("max_results", 50))
        self.max_pages = max(1, min(int(self.config.get("max_pages", 3)), 5))

    @property
    def provider_name(self):
        return "socialcrawl"

    @property
    def display_name(self):
        return "SocialCrawl (Facebook + Instagram)"

    @staticmethod
    def _rows(payload):
        """Extract PostList rows from SocialCrawl's documented envelope.

        Endpoints normally return data.items[].post. Accept a few equivalent
        wrappers as SocialCrawl adds endpoint-specific result envelopes.
        """
        if isinstance(payload, list):
            return payload
        if not isinstance(payload, dict):
            return []
        candidates = [payload.get("data"), payload]
        for data in candidates:
            if isinstance(data, list):
                return data
            if not isinstance(data, dict):
                continue
            for key in ("items", "results", "posts", "videos", "reels", "hits", "edges"):
                rows = data.get(key)
                if isinstance(rows, list):
                    return rows
            # Some route adapters wrap the PostList one level deeper.
            for key in ("result", "response", "payload", "search_results"):
                nested = data.get(key)
                if isinstance(nested, dict):
                    for row_key in ("items", "results", "posts", "videos", "reels", "hits"):
                        rows = nested.get(row_key)
                        if isinstance(rows, list):
                            return rows
            post = data.get("post")
            if isinstance(post, dict):
                return [{"post": post}]
        return []

    @staticmethod
    def _pagination(payload):
        if not isinstance(payload, dict):
            return None
        # SocialCrawl pagination is at the response root, alongside data.items.
        pagination = payload.get("pagination")
        if isinstance(pagination, dict):
            return pagination.get("next_cursor")
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        pagination = data.get("pagination")
        return pagination.get("next_cursor") if isinstance(pagination, dict) else data.get("next_cursor")

    async def discover_videos(self, query: Optional[str] = None, limit: int = 10) -> ProviderResult:
        if not self.api_key:
            return ProviderResult(success=False, provider_name=self.provider_name,
                                  error_message="SOCIALCRAWL_API_KEY is not configured")

        # Short topic phrases perform better on Instagram's relevance-ranked
        # search surface; avoid sending the unnatural phrase "trending viral videos".
        term = (query or "viral").strip()[:180]
        instagram_popular_term = (query or "viral").strip()[:180]
        requested = max(1, min(int(limit), self.max_results, 50))
        headers = {"x-api-key": self.api_key, "accept": "application/json"}
        diagnostics = {"instagram": {"status": "pending", "endpoints": []},
                       "facebook": {"status": "pending", "endpoints": []}}
        raw_rows = []
        errors = []

        async def get_json(client, platform, endpoint, params=None):
            path = f"{self.base_url}/{platform}/{endpoint.lstrip('/')}"
            # Idempotency-Key prevents duplicate billing if the transport retries.
            headers_for_call = {**headers, "Idempotency-Key": str(uuid.uuid4())}
            timeout = 46 if platform == "instagram" else 46
            response = await client.get(path, params=params or {}, headers=headers_for_call, timeout=timeout)
            if getattr(response, "status_code", 200) == 404:
                payload = {}
                # SocialCrawl refunds RESOURCE_NOT_FOUND / unavailable result surfaces.
                diagnostics[platform]["endpoints"].append({"endpoint": endpoint, "rows": 0, "status": "not_found"})
                return payload
            payload = response.json() if getattr(response, "content", b"x") else {}
            response.raise_for_status()
            if isinstance(payload, dict) and payload.get("success") is False:
                error = payload.get("error") or {}
                raise RuntimeError(f"{error.get('type', 'API_ERROR')}: {error.get('message', 'SocialCrawl request failed')}")
            rows = self._rows(payload)
            data_block = payload.get("data") if isinstance(payload.get("data"), dict) else {}
            first_row = rows[0] if rows and isinstance(rows[0], dict) else {}
            first_post = first_row.get("post") if isinstance(first_row.get("post"), dict) else first_row
            diagnostics[platform]["endpoints"].append({
                "endpoint": endpoint, "rows": len(rows),
                "credits_used": payload.get("credits_used"),
                "request_id": payload.get("request_id"),
                "cached": payload.get("cached", False),
                "data_keys": sorted(data_block.keys()),
                "sample_row_keys": sorted(first_row.keys()),
                "sample_post_keys": sorted(first_post.keys()) if isinstance(first_post, dict) else [],
            })
            raw_rows.extend({
                "platform": platform,
                "post": (r.get("post") if isinstance(r, dict) and isinstance(r.get("post"), dict) else r),
                "endpoint": endpoint,
                "computed": r.get("computed", {}) if isinstance(r, dict) else {},
            } for r in rows if isinstance(r, dict))
            return payload

        async def instagram_lane(client, endpoint, params):
            try:
                return await get_json(client, "instagram", endpoint, params)
            except Exception as exc:
                errors.append(f"instagram/{endpoint}: {type(exc).__name__}: {str(exc)[:180]}")
                logger.warning("SocialCrawl Instagram %s failed: %s", endpoint, type(exc).__name__)
                return None

        def instagram_bucket_count(bucket):
            found = set()
            for row in raw_rows:
                if row.get("platform") != "instagram":
                    continue
                post = row.get("post") if isinstance(row.get("post"), dict) else row
                if _row_bucket("instagram", post, row.get("endpoint")) == bucket:
                    url = str(_first(post, "url", "permalink", "link") or "").split("?")[0].rstrip("/").lower()
                    if url:
                        found.add(url)
            return len(found)

        try:
            limits = httpx.Limits(max_connections=8, max_keepalive_connections=4)
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True, limits=limits) as client:
                # Fetch independent Instagram lanes in parallel. Trending is a small
                # global batch; keyword search supplements it and popular search is
                # accepted only when the returned row is actually a video.
                instagram_tasks = [
                    instagram_lane(client, "reels/trending", {}),
                    instagram_lane(client, "search/reels", {"query": term}),
                    instagram_lane(client, "search/popular", {"query": instagram_popular_term, "limit": 10, "include": "engagement"}),
                ]
                facebook_task = None
                try:
                    facebook_task = asyncio.create_task(get_json(
                        client, "facebook", "search/videos", {"query": term, "include": "details"}
                    ))
                except Exception:
                    pass
                instagram_payloads = await asyncio.gather(*instagram_tasks, return_exceptions=True)
                reels_search_payload = instagram_payloads[1] if len(instagram_payloads) > 1 else None
                popular_payload = instagram_payloads[2] if len(instagram_payloads) > 2 else None

                # Search Popular can be disabled for individual API accounts. When
                # that route returns RESOURCE_NOT_FOUND, use the supported hashtag
                # feed as a bounded fallback for standard /p/ video posts.
                popular_diag = diagnostics["instagram"]["endpoints"]
                popular_unavailable = any(x.get("endpoint") == "search/popular" and x.get("status") == "not_found" for x in popular_diag)
                if popular_unavailable and instagram_bucket_count("video") < 5:
                    await instagram_lane(client, "search/hashtag", {
                        "hashtag": "viral", "type": "top", "include": "engagement", "max_pages": 1, "max_items": 20,
                    })

                # Page only when a quota bucket is still short. Instagram search
                # pages are cheap; avoid repeated 5-credit trending calls.
                reels_cursor = self._pagination(reels_search_payload) if isinstance(reels_search_payload, dict) else None
                popular_cursor = self._pagination(popular_payload) if isinstance(popular_payload, dict) else None
                for _page in range(2, self.max_pages + 1):
                    if instagram_bucket_count("reel") < 5 and reels_cursor:
                        next_reels = await instagram_lane(client, "search/reels", {
                            "query": term, "cursor": reels_cursor,
                        })
                        reels_cursor = self._pagination(next_reels) if isinstance(next_reels, dict) else None
                    if instagram_bucket_count("video") < 5 and popular_cursor:
                        next_popular = await instagram_lane(client, "search/popular", {
                            "query": instagram_popular_term, "cursor": popular_cursor,
                            "limit": 10, "include": "engagement",
                        })
                        popular_cursor = self._pagination(next_popular) if isinstance(next_popular, dict) else None
                cursor = None
                for page in range(self.max_pages):
                    # First page was started alongside Instagram requests.
                    if page == 0:
                        try:
                            payload = await facebook_task if facebook_task else {}
                        except Exception as exc:
                            errors.append(f"facebook/search/videos: {type(exc).__name__}: {str(exc)[:180]}")
                            break
                    else:
                        try:
                            payload = await get_json(client, "facebook", "search/videos", {
                                "query": term, "include": "details", "cursor": cursor,
                            })
                        except Exception as exc:
                            errors.append(f"facebook/search/videos: {type(exc).__name__}: {str(exc)[:180]}")
                            break
                    pagination = payload.get("pagination", {}) if isinstance(payload, dict) else {}
                    cursor = pagination.get("next_cursor") if isinstance(pagination, dict) else self._pagination(payload)
                    has_more = pagination.get("has_more", bool(cursor)) if isinstance(pagination, dict) else bool(cursor)
                    if not has_more or not cursor:
                        break
                    # Stop paging once Facebook has supplied a useful pool for both
                    # content buckets; do not spend credits just to fill duplicates.
                    fb_rows = [r for r in raw_rows if r["platform"] == "facebook"]
                    fb_buckets = [_row_bucket("facebook", r.get("post"), r.get("endpoint")) for r in fb_rows]
                    reels = sum(1 for bucket in fb_buckets if bucket == "reel")
                    standard_videos = sum(1 for bucket in fb_buckets if bucket == "video")
                    if reels >= 5 and standard_videos >= 5:
                        break
        except Exception as exc:
            logger.warning("SocialCrawl request failed: %s", type(exc).__name__)
            return ProviderResult(success=False, provider_name=self.provider_name,
                                  error_message=f"SocialCrawl request failed: {type(exc).__name__}",
                                  source_diagnostics=diagnostics)

        videos = []
        seen = set()
        per_bucket = {"instagram": {"reel": 0, "video": 0}, "facebook": {"reel": 0, "video": 0}}
        for row in raw_rows:
            post = row.get("post") if isinstance(row.get("post"), dict) else row
            platform = row.get("platform")
            if platform not in {"facebook", "instagram"} or not isinstance(post, dict):
                continue
            author = post.get("author") if isinstance(post.get("author"), dict) else {}
            media = post.get("media") if isinstance(post.get("media"), dict) else {}
            ext = post.get("ext") if isinstance(post.get("ext"), dict) else {}
            engagement = post.get("engagement") if isinstance(post.get("engagement"), dict) else {}
            stats = post.get("stats") if isinstance(post.get("stats"), dict) else {}
            metrics = post.get("metrics") if isinstance(post.get("metrics"), dict) else {}
            computed = row.get("computed") if isinstance(row.get("computed"), dict) else {}
            content = post.get("content") if isinstance(post.get("content"), dict) else {}
            url = _first(post, "url", "permalink", "link")
            if not url or not str(url).startswith("http"):
                continue
            host = (urlparse(str(url)).hostname or "").lower()
            if platform == "instagram" and not (host.endswith("instagram.com") or host.endswith("instagr.am")):
                continue
            if platform == "facebook" and not (host.endswith("facebook.com") or host.endswith("fb.watch")):
                continue
            media_type = str(_first(post, "media_type", "type", "content_type") or
                             _first(media, "type", "media_type") or ext.get("media_type") or ext.get("post_type") or "").lower()
            bucket = _row_bucket(platform, post, row.get("endpoint"))
            if bucket is None:
                continue
            is_reel = bucket == "reel"
            if per_bucket[platform][bucket] >= requested:
                continue
            canonical = str(url).split("?")[0].rstrip("/").lower()
            if canonical in seen:
                continue
            seen.add(canonical)

            content = post.get("content") if isinstance(post.get("content"), dict) else {}
            title = _first(post, "title", "caption", "text") or _first(content, "text") or f"{platform.title()} {'Reel' if is_reel else 'Video'}"
            thumb = (_first(post, "thumbnail_url", "thumbnail", "display_url") or
                     _first(content, "thumbnail_url", "thumbnail") or
                     _first(media, "thumbnail_url", "thumbnail"))
            published = _parse_date(_first(post, "published_at", "created_at", "timestamp", "taken_at"))
            views = _coalesce(_first(post, "view_count", "views", "video_views"), _first(engagement, "views", "view_count", "plays", "play_count"), _first(stats, "views", "view_count", "plays"), _first(metrics, "views", "view_count"), _first(ext, "play_count", "instagram_views", "facebook_views", "video_views"), _first(computed, "views", "view_count"))
            likes = _coalesce(_first(post, "like_count", "likes"), _first(engagement, "likes", "like_count"), _first(stats, "likes", "like_count"), _first(metrics, "likes", "like_count"), _first(computed, "likes", "like_count"))
            comments = _coalesce(_first(post, "comment_count", "comments"), _first(engagement, "comments", "comment_count"), _first(stats, "comments", "comment_count"), _first(metrics, "comments", "comment_count"), _first(computed, "comments", "comment_count"))
            metadata = {
                "provider": self.provider_name,
                "discovery_method": "socialcrawl_instagram_trending" if platform == "instagram" and row.get("endpoint") == "reels/trending" else "socialcrawl_public_video_search",
                "discovery_endpoint": row.get("endpoint"),
                "trend_scope": "platform_trending" if platform == "instagram" and row.get("endpoint") == "reels/trending" else "topic_search",
                "media_type": media_type or ("REEL" if is_reel else "VIDEO"),
                "upload_date_status": "available" if published else "unavailable_from_search_endpoint",
                "thumbnail_status": "available" if thumb else "unavailable_from_source",
                "content_type": "reel" if is_reel else "video",
                "is_reel": is_reel,
                "socialcrawl_post_id": _first(post, "id", "post_id"),
                "source_metadata_provider": "socialcrawl",
                "category_source": "socialcrawl_computed" if computed.get("content_category") else "text_classifier",
                "engagement_source": "socialcrawl",
            }
            category = _infer_category(post, computed)
            def as_int(value):
                try:
                    return int(str(value).replace(",", "").strip()) if value is not None else None
                except (TypeError, ValueError):
                    return None

            videos.append(VideoInfo(
                title=str(title)[:500], description=str(_first(post, "description", "caption", "text") or _first(content, "text") or "")[:4000],
                url=str(url), thumbnail_url=str(thumb) if thumb else None,
                creator_name=str(_first(author, "name", "display_name", "username", "handle") or _first(post, "author_name", "username") or "Unknown creator"),
                platform=platform, published_at=published,
                view_count=as_int(views),
                like_count=as_int(likes),
                comment_count=as_int(comments),
                tags=[platform, "reel" if is_reel else "video", "socialcrawl"],
                category=category, source_metadata=metadata,
            ))
            per_bucket[platform][bucket] += 1

        for platform in diagnostics:
            buckets = per_bucket[platform]
            diagnostics[platform]["counts"] = {"reels": buckets["reel"], "videos": buckets["video"]}
            diagnostics[platform]["raw_rows"] = sum(1 for row in raw_rows if row.get("platform") == platform)
            diagnostics[platform]["status"] = "ok" if sum(buckets.values()) else "empty"
            diagnostics[platform]["quota_target_met"] = buckets["reel"] >= 5 and buckets["video"] >= 5
        return ProviderResult(success=bool(videos), provider_name=self.provider_name,
                              videos=videos, total_found=len(raw_rows),
                              error_message="; ".join(errors) if errors and not videos else None,
                              source_diagnostics={"platforms": diagnostics, "errors": errors,
                                                  "facebook_global_trending_available": False})

    async def fetch_video_metadata(self, video_url: str):
        # Search/trending responses already contain the metadata used by the feed.
        return None

def register_socialcrawl_provider(registry, config=None):
    provider = SocialCrawlProvider((config or {}).get("socialcrawl", {}))
    registry.register_provider(provider.provider_name, provider)
    return provider
