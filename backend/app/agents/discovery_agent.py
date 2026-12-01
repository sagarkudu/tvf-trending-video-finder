"""Multi-Source Discovery Agent - Discovers videos from multiple independent sources."""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from app.agents.base import BaseVideoAgent, AgentResult
from app.discovery.providers.registry import get_registry
from app.models.source_provider_models import VideoInfo

logger = logging.getLogger(__name__)


class MultiSourceDiscoveryAgent(BaseVideoAgent):
    """
    Agent responsible for discovering videos across multiple independent sources.

    Responsibilities:
    - Execute discovery across all active providers
    - Normalize discovery results
    - Collect video URLs and available metadata
    - Handle provider errors gracefully
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(
            name="MultiSourceDiscovery",
            description="Discovers trending videos from multiple independent sources across the internet",
            config=config,
        )

        # Configuration
        self.max_providers = config.get("max_providers", 20)
        self.max_results_per_provider = config.get("max_results_per_provider", 20)
        self.search_keywords = config.get(
            "search_keywords",
            [
                "trending", "viral", "popular", "trending now",
                "most watched", "going viral", "viral video",
                "trending today", "popular video", "trending on"
            ]
        )

    async def _run(
        self,
        keywords: Optional[List[str]] = None,
        limit: int = 100,
        active_only: bool = True,
    ) -> Dict[str, Any]:
        """Execute multi-source video discovery."""
        import asyncio

        registry = get_registry()
        all_videos: List[VideoInfo] = []

        # Get active providers
        if active_only:
            providers = registry.get_active_providers()
        else:
            providers = list(registry.get_all_providers().values())

        if not providers:
            return {
                "success": False,
                "message": "No active discovery providers available",
                "data": {"videos": [], "provider_results": {}},
            }

        search_terms = keywords or self.search_keywords
        search_query = " ".join(search_terms[:3]) if keywords else None
        broad_providers = {"instagram", "facebook", "rss_feed", "media_news", "web_indexer", "reddit", "reddit_video"}

        async def discover_from_provider(provider) -> Dict[str, Any]:
            """Discover videos from a single provider."""
            try:
                # Providers have different discovery semantics: Instagram expects a single
                # hashtag, Facebook reads authorized Page feeds, and feed/indexer sources
                # perform broad discovery. Do not send a multiword query as an Instagram tag.
                query = None if provider.provider_name in broad_providers else search_query
                result = await provider.discover_videos(query=query, limit=min(self.max_results_per_provider, limit))

                return {
                    "provider_name": provider.provider_name,
                    "success": result.success,
                    "video_count": len(result.videos),
                    "error": result.error_message,
                    "videos": result.videos,
                }
            except Exception as e:
                logger.error(f"Error discovering from {provider.provider_name}: {e}")
                return {
                    "provider_name": provider.provider_name,
                    "success": False,
                    "error": str(e),
                    "videos": [],
                }

        # Discover from all providers in parallel
        discovery_results = await asyncio.gather(
            *[discover_from_provider(p) for p in providers[:self.max_providers]],
            return_exceptions=True,
        )

        # Process results
        provider_results = {}
        successful_providers = []

        for result in discovery_results:
            if isinstance(result, Exception):
                logger.error(f"Provider discovery raised exception: {result}")
                continue

            provider_name = result["provider_name"]
            provider_results[provider_name] = {
                "success": result["success"],
                "video_count": result["video_count"],
                "error": result.get("error"),
            }

            if result["success"] and result["videos"]:
                all_videos.extend(result["videos"])
                successful_providers.append(provider_name)

        # Deduplicate videos across providers
        unique_videos = self._deduplicate_videos(all_videos)[:limit]

        return {
            "data": {
                "videos": unique_videos,
                "provider_results": provider_results,
            },
            "message": f"Discovered {len(unique_videos)} unique videos from {len(successful_providers)} providers",
            "confidence": min(1.0, len(successful_providers) / max(len(providers), 1)),
        }

    def _deduplicate_videos(self, videos: List[VideoInfo]) -> List[VideoInfo]:
        """Remove duplicate videos based on URL."""
        seen_urls = set()
        unique_videos = []

        for video in videos:
            normalized_url = video.url.rstrip("/").lower()
            if normalized_url not in seen_urls:
                seen_urls.add(normalized_url)
                unique_videos.append(video)

        return unique_videos

    def get_provider_info(self) -> str:
        """Get information about this agent's operation."""
        return f"""
Multi-Source Discovery Agent Information:
- Max providers: {self.max_providers}
- Max results per provider: {self.max_results_per_provider}
- Default search keywords: {', '.join(self.search_keywords[:5])}...
- Active discovery sources will be queried in parallel
- Results are deduplicated by normalized URL
        """