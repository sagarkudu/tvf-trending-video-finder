"""Provider registry for managing video discovery sources."""

from typing import Dict, List, Optional, Type
import logging

from app.discovery.base.provider import VideoProvider, ProviderResult
from app.models.source_provider_models import VideoInfo

logger = logging.getLogger(__name__)


class ProviderRegistry:
    """
    Registry for managing video discovery providers.

    Provides:
    - Registration of multiple discovery providers
    - Dynamic enabling/disabling of providers
    - Provider status tracking
    - Coordinated discovery across providers
    """

    def __init__(self):
        self._providers: Dict[str, VideoProvider] = {}
        self._provider_classes: Dict[str, Type[VideoProvider]] = {}

    def register_provider(self, name: str, provider: VideoProvider) -> None:
        """
        Register a provider instance.

        Args:
            name: Unique provider identifier
            provider: Provider instance to register
        """
        self._providers[name] = provider
        self._provider_classes[name] = provider.__class__
        logger.info(f"Registered provider: {name}")

    def unregister_provider(self, name: str) -> bool:
        """
        Unregister a provider.

        Args:
            name: Provider identifier to remove

        Returns:
            True if provider was removed, False if not found
        """
        if name in self._providers:
            del self._providers[name]
            if name in self._provider_classes:
                del self._provider_classes[name]
            logger.info(f"Unregistered provider: {name}")
            return True
        return False

    def get_provider(self, name: str) -> Optional[VideoProvider]:
        """Get a provider by name."""
        return self._providers.get(name)

    def get_active_providers(self) -> List[VideoProvider]:
        """Get all currently active providers."""
        return [
            p for p in self._providers.values()
            if p.is_active and p.error_count < 5
        ]

    def get_enabled_providers(self) -> List[VideoProvider]:
        """Alias for get_active_providers."""
        return self.get_active_providers()

    def get_all_providers(self) -> Dict[str, VideoProvider]:
        """Get all registered providers."""
        return self._providers.copy()

    def enable_provider(self, name: str) -> bool:
        """Enable a disabled provider."""
        provider = self._providers.get(name)
        if provider:
            provider.is_active = True
            logger.info(f"Enabled provider: {name}")
            return True
        return False

    def disable_provider(self, name: str) -> bool:
        """Disable an active provider."""
        provider = self._providers.get(name)
        if provider:
            provider.is_active = False
            logger.info(f"Disabled provider: {name}")
            return True
        return False

    def get_provider_status(self) -> Dict[str, dict]:
        """Get status information for all providers."""
        status = {}
        for name, provider in self._providers.items():
            status[name] = {
                "provider_name": provider.provider_name,
                "display_name": provider.display_name,
                "is_active": provider.is_active,
                "error_count": provider.error_count,
                "last_success_at": provider.last_success_at.isoformat() if provider.last_success_at else None,
                "last_failure_at": provider.last_failure_at.isoformat() if provider.last_failure_at else None,
            }
        return status

    async def discover_from_all(self, query: Optional[str] = None, limit: int = 10) -> Dict[str, ProviderResult]:
        """
        Discover videos from all active providers in parallel.

        Args:
            query: Optional search query
            limit: Maximum videos per provider

        Returns:
            Dictionary mapping provider names to their results
        """
        import asyncio

        results = {}
        active_providers = self.get_active_providers()

        async def discover_one(provider: VideoProvider) -> ProviderResult:
            try:
                return await provider.discover_videos(query=query, limit=limit)
            except Exception as e:
                logger.error(f"Error discovering from {provider.provider_name}: {e}")
                return ProviderResult(
                    success=False,
                    provider_name=provider.provider_name,
                    error_message=str(e),
                )

        # Execute all discovery in parallel
        if active_providers:
            discovery_tasks = [
                discover_one(provider) for provider in active_providers
            ]
            discovery_results = await asyncio.gather(*discovery_tasks)

            for result in discovery_results:
                results[result.provider_name] = result

        return results

    def deduplicate_videos(self, video_lists: Dict[str, List[VideoInfo]]) -> List[VideoInfo]:
        """
        Remove duplicate videos across provider results.

        Deduplication is done by URL normalization and matching.

        Args:
            video_lists: Dictionary mapping provider names to their video lists

        Returns:
            Deduplicated list of unique videos
        """
        seen_urls = set()
        unique_videos = []

        # Process providers in order (configurable)
        for provider_name, videos in video_lists.items():
            for video in videos:
                normalized_url = self._normalize_url(video.url)

                if normalized_url not in seen_urls:
                    seen_urls.add(normalized_url)
                    video.source_metadata = video.source_metadata or {}
                    video.source_metadata["provider"] = provider_name
                    unique_videos.append(video)

        logger.info(f"Deduplication: {sum(len(v) for v in video_lists.values())} -> {len(unique_videos)} videos")
        return unique_videos

    def _normalize_url(self, url: str) -> str:
        """Normalize URL for comparison."""
        # Basic normalization - lowercase and strip trailing slash
        return url.lower().rstrip("/")

    def get_providers_by_type(self, provider_type: str) -> List[VideoProvider]:
        """Get providers filtered by type (to be implemented by subclasses)."""
        return []

    def clear_provider_cache(self, name: Optional[str] = None) -> None:
        """Clear cached data for a specific provider or all providers."""
        if name:
            provider = self._providers.get(name)
            if provider:
                # Clear provider-specific cache
                pass
        else:
            # Clear all providers
            for provider in self._providers.values():
                # Clear provider-specific cache
                pass

    def __repr__(self) -> str:
        return f"ProviderRegistry(providers={list(self._providers.keys())})"


# Global registry instance
_registry: Optional[ProviderRegistry] = None


def get_registry() -> ProviderRegistry:
    """Get the global provider registry instance."""
    global _registry
    if _registry is None:
        _registry = ProviderRegistry()
    return _registry


def reset_registry() -> None:
    """Reset the global registry (useful for testing)."""
    global _registry
    _registry = None