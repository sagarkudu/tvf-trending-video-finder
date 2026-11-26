"""Redis caching layer for the viral video platform."""

import json
import logging
from typing import Optional, Dict, Any, Union
from datetime import datetime
import pickle
import hashlib

try:
    import redis
    from redis.asyncio import Redis as AsyncRedis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    redis = None
    AsyncRedis = None

from app.core.config import settings

logger = logging.getLogger(__name__)


class CacheService:
    """
    Redis-based caching service for video data and trends.

    Provides:
    - Video metadata caching
    - Trending results caching
    - Provider status caching
    - Verification result caching
    """

    def __init__(self, redis_url: Optional[str] = None):
        """Initialize cache service with Redis connection."""
        self.redis_url = redis_url or settings.REDIS_URL or f"redis://{settings.REDIS_SERVER}:{settings.REDIS_PORT}/{settings.REDIS_DB}"
        self._client: Optional[AsyncRedis] = None
        self._is_available = False

    async def connect(self) -> None:
        """Connect to Redis."""
        if not REDIS_AVAILABLE:
            logger.warning("Redis not available, caching disabled")
            self._is_available = False
            return

        try:
            self._client = AsyncRedis.from_url(
                self.redis_url,
                decode_responses=False,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
            await self._client.ping()
            self._is_available = True
            logger.info(f"Connected to Redis at {self.redis_url}")
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}")
            self._is_available = False

    async def disconnect(self) -> None:
        """Disconnect from Redis."""
        if self._client:
            await self._client.close()
            self._client = None
        self._is_available = False

    @property
    def is_available(self) -> bool:
        """Check if Redis is available."""
        return self._is_available and self._client is not None

    def _make_key(self, *parts: str) -> str:
        """Create a cache key from parts."""
        return ":".join(str(p) for p in parts)

    def _hash_key(self, key: str) -> str:
        """Create a hashed version of the key for complex objects."""
        return hashlib.md5(key.encode()).hexdigest()

    async def get(self, key: str) -> Optional[Any]:
        """Get a value from cache."""
        if not self.is_available:
            return None

        try:
            value = await self._client.get(key)
            if value is None:
                return None

            # Try to deserialize as JSON first, then pickle
            try:
                return json.loads(value)
            except (json.JSONDecodeError, TypeError):
                return pickle.loads(value)

        except Exception as e:
            logger.error(f"Cache get error for key {key}: {e}")
            return None

    async def set(
        self,
        key: str,
        value: Any,
        ttl_seconds: int = None,
        expire: bool = True,
    ) -> bool:
        """Set a value in cache."""
        if not self.is_available:
            return False

        if ttl_seconds is None:
            ttl_seconds = settings.TRENDING_CACHE_TTL_SECONDS

        try:
            # Serialize value
            try:
                serialized = json.dumps(value, default=str)
            except (TypeError, ValueError):
                serialized = pickle.dumps(value)

            if expire:
                await self._client.setex(key, ttl_seconds, serialized)
            else:
                await self._client.set(key, serialized)

            return True

        except Exception as e:
            logger.error(f"Cache set error for key {key}: {e}")
            return False

    async def delete(self, key: str) -> bool:
        """Delete a key from cache."""
        if not self.is_available:
            return False

        try:
            result = await self._client.delete(key)
            return result > 0
        except Exception as e:
            logger.error(f"Cache delete error for key {key}: {e}")
            return False

    async def exists(self, key: str) -> bool:
        """Check if a key exists."""
        if not self.is_available:
            return False

        try:
            return await self._client.exists(key) > 0
        except Exception as e:
            logger.error(f"Cache exists error for key {key}: {e}")
            return False

    async def ttl(self, key: str) -> int:
        """Get TTL for a key in seconds."""
        if not self.is_available:
            return -1

        try:
            return await self._client.ttl(key)
        except Exception as e:
            logger.error(f"Cache TTL error for key {key}: {e}")
            return -1

    # Specific cache methods for video data

    async def get_trending_videos(self) -> Optional[list]:
        """Get cached trending videos."""
        return await self.get(self._make_key("trending", "videos"))

    async def set_trending_videos(self, videos: list, ttl: int = None) -> bool:
        """Cache trending videos."""
        return await self.set(
            self._make_key("trending", "videos"),
            videos,
            ttl or settings.TRENDING_CACHE_TTL_SECONDS
        )

    async def get_video(self, video_id: int) -> Optional[Dict[str, Any]]:
        """Get cached video data."""
        return await self.get(self._make_key("video", str(video_id)))

    async def set_video(self, video_id: int, video_data: Dict[str, Any], ttl: int = None) -> bool:
        """Cache video data."""
        return await self.set(
            self._make_key("video", str(video_id)),
            video_data,
            ttl or settings.VIDEO_VERIFICATION_TTL_SECONDS
        )

    async def get_video_metrics(self, video_id: int) -> Optional[Dict[str, Any]]:
        """Get cached video metrics."""
        return await self.get(self._make_key("video", str(video_id), "metrics"))

    async def set_video_metrics(self, video_id: int, metrics: Dict[str, Any], ttl: int = None) -> bool:
        """Cache video metrics."""
        return await self.set(
            self._make_key("video", str(video_id), "metrics"),
            metrics,
            ttl or settings.VIDEO_VERIFICATION_TTL_SECONDS
        )

    async def get_video_verification(self, video_id: int) -> Optional[Dict[str, Any]]:
        """Get cached video verification result."""
        return await self.get(self._make_key("video", str(video_id), "verification"))

    async def set_video_verification(self, video_id: int, verification: Dict[str, Any], ttl: int = None) -> bool:
        """Cache video verification result."""
        return await self.set(
            self._make_key("video", str(video_id), "verification"),
            verification,
            ttl or settings.VIDEO_VERIFICATION_TTL_SECONDS
        )

    async def get_provider_status(self, provider_name: str) -> Optional[Dict[str, Any]]:
        """Get cached provider status."""
        return await self.get(self._make_key("provider", provider_name, "status"))

    async def set_provider_status(self, provider_name: str, status: Dict[str, Any], ttl: int = 300) -> bool:
        """Cache provider status."""
        return await self.set(self._make_key("provider", provider_name, "status"), status, ttl)

    async def get_category_trending(self, category: str, limit: int = 10) -> Optional[list]:
        """Get cached trending videos for a category."""
        return await self.get(self._make_key("category", category, "trending", str(limit)))

    async def set_category_trending(self, category: str, videos: list, limit: int = 10, ttl: int = None) -> bool:
        """Cache trending videos for a category."""
        return await self.set(
            self._make_key("category", category, "trending", str(limit)),
            videos,
            ttl or settings.TRENDING_CACHE_TTL_SECONDS
        )

    async def get_ai_insights(self) -> Optional[Dict[str, Any]]:
        """Get cached AI insights."""
        return await self.get(self._make_key("insights", "daily"))

    async def set_ai_insights(self, insights: Dict[str, Any], ttl: int = None) -> bool:
        """Cache AI insights."""
        return await self.set(
            self._make_key("insights", "daily"),
            insights,
            ttl or settings.TRENDING_CACHE_TTL_SECONDS
        )

    async def clear_pattern(self, pattern: str) -> int:
        """Clear all keys matching a pattern."""
        if not self.is_available:
            return 0

        try:
            keys = await self._client.keys(f"*{pattern}*")
            if keys:
                return await self._client.delete(*keys)
            return 0
        except Exception as e:
            logger.error(f"Cache clear pattern error for {pattern}: {e}")
            return 0

    async def flush_all(self) -> bool:
        """Flush all cached data (dangerous!)."""
        if not self.is_available:
            return False

        try:
            await self._client.flushall()
            logger.warning("Cache flushed - all data cleared")
            return True
        except Exception as e:
            logger.error(f"Cache flush all error: {e}")
            return False


# Singleton instance
_cache_service: Optional[CacheService] = None


def get_cache_service() -> CacheService:
    """Get the global cache service instance."""
    global _cache_service
    if _cache_service is None:
        _cache_service = CacheService()
    return _cache_service


async def init_cache() -> None:
    """Initialize the cache service connection."""
    service = get_cache_service()
    await service.connect()


async def close_cache() -> None:
    """Close the cache service connection."""
    if _cache_service:
        await _cache_service.disconnect()
        _cache_service = None