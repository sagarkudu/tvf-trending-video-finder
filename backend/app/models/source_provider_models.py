"""Provider registry ORM model and normalized provider payload schemas."""
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Column, Integer, String, Text, DateTime, Float, JSON
from app.db.base import Base


class VideoInfo(BaseModel):
    """Normalized video record returned by discovery providers."""
    model_config = ConfigDict(extra="allow")
    title: str
    description: Optional[str] = None
    url: str
    thumbnail_url: Optional[str] = None
    creator_name: Optional[str] = None
    platform: Optional[str] = None
    published_at: Optional[datetime] = None
    duration: Optional[float] = None
    view_count: Optional[int] = None
    like_count: Optional[int] = None
    comment_count: Optional[int] = None
    tags: list[str] = Field(default_factory=list)
    category: Optional[str] = None
    source_metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderResult(BaseModel):
    """Result envelope for a provider discovery operation."""
    model_config = ConfigDict(extra="allow")
    success: bool
    provider_name: str
    videos: list[VideoInfo] = Field(default_factory=list)
    error_message: Optional[str] = None
    total_found: Optional[int] = None


class SocialMetrics(BaseModel):
    model_config = ConfigDict(extra="allow")
    view_count: Optional[int] = None
    like_count: Optional[int] = None
    comment_count: Optional[int] = None
    share_count: Optional[int] = None


class SourceProvider(Base):
    """Registry of configured discovery providers."""
    __tablename__ = "source_providers"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    display_name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(String(10), default="true", nullable=False)
    priority = Column(Integer, default=100, nullable=False)
    config = Column(JSON, nullable=True)
    reliability_score = Column(Float, default=1.0, nullable=False)
    last_success_at = Column(DateTime, nullable=True)
    last_failure_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
