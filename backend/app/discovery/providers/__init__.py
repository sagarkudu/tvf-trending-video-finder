"""Video discovery providers package.

This package contains provider implementations for discovering videos
from various sources on the internet.

Each provider implements the VideoProvider base class and follows
the normalization interface for returning VideoInfo objects.
"""

from app.discovery.base.provider import VideoProvider, ProviderResult, VideoInfo
from app.models.source_provider_models import (
    VideoInfo as VideoInfoModel,
    ProviderResult as ProviderResultModel,
    SocialMetrics,
)

__all__ = [
    "VideoProvider",
    "ProviderResult",
    "VideoInfo",
    "VideoInfoModel",
    "ProviderResultModel",
    "SocialMetrics",
]