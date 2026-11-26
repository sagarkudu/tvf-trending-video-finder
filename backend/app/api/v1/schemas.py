"""Pydantic schemas for API request and response models."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, HttpUrl


class VideoBase(BaseModel):
    title: str
    description: Optional[str] = None
    original_url: HttpUrl
    thumbnail_url: Optional[HttpUrl] = None
    creator_name: Optional[str] = None
    source_platform: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    summary: Optional[str] = None
    published_at: Optional[datetime] = None


class VideoCreate(VideoBase):
    pass


class VideoInDBBase(VideoBase):
    id: int
    created_at: datetime
    updated_at: datetime
    status: str
    verification_confidence: float
    last_verified_at: Optional[datetime]

    class Config:
        from_attributes = True


class VideoResponse(VideoInDBBase):
    verified_view_count: Optional[int] = None
    verified_like_count: Optional[int] = None
    verified_comment_count: Optional[int] = None


class VideoSourceSchema(BaseModel):
    id: int
    video_id: int
    provider_name: str
    source_url: HttpUrl
    discovered_at: datetime
    source_metadata: Optional[Dict[str, Any]] = None
    is_primary: bool

    class Config:
        from_attributes = True


class VideoMetricsSchema(BaseModel):
    id: int
    video_id: int
    view_count: Optional[int] = None
    like_count: Optional[int] = None
    comment_count: Optional[int] = None
    share_count: Optional[int] = None
    captured_at: datetime

    class Config:
        from_attributes = True


class VideoVerificationSchema(BaseModel):
    id: int
    video_id: int
    status: str
    confidence: float
    verified_at: datetime
    url_resolves: bool
    has_video_content: bool
    thumbnail_valid: bool
    metadata_consistent: bool
    issues: Optional[List[str]] = None
    verification_method: Optional[str] = None
    verification_details: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class ViralScoreSchema(BaseModel):
    id: int
    video_id: int
    calculated_at: datetime
    view_growth_score: Optional[float] = None
    engagement_rate_score: Optional[float] = None
    engagement_growth_score: Optional[float] = None
    recency_score: Optional[float] = None
    cross_source_score: Optional[float] = None
    topic_momentum_score: Optional[float] = None
    total_score: float
    confidence: float
    score_breakdown: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class TrendingRankingSchema(BaseModel):
    id: int
    video_id: int
    position: int
    rank_date: datetime
    ranking_reason: Optional[str] = None
    score: Optional[float] = None
    video: Optional[VideoResponse] = None # Nested video details

    class Config:
        from_attributes = True


class AIInsightSchema(BaseModel):
    id: int
    created_at: datetime
    insight_type: str
    title: str
    content: str
    confidence: float
    related_videos: Optional[List[int]] = None

    class Config:
        from_attributes = True


class SourceProviderSchema(BaseModel):
    id: int
    name: str
    display_name: str
    description: Optional[str] = None
    is_active: bool
    priority: int
    config: Optional[Dict[str, Any]] = None
    reliability_score: float
    last_success_at: Optional[datetime]
    last_failure_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DiscoveryJobSchema(BaseModel):
    id: int
    job_type: str
    status: str
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    error_message: Optional[str]
    result_summary: Optional[Dict[str, Any]]
    provider_names: Optional[List[str]]

    class Config:
        from_attributes = True