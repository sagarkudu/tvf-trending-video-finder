"""Video-related database models."""
from datetime import datetime
from enum import Enum
from sqlalchemy import Column, Integer, String, Text, DateTime, Float, Boolean, JSON, ForeignKey
from sqlalchemy.orm import relationship

from app.db.base import Base

class VideoStatus(str, Enum):
    VERIFIED = "verified"
    PARTIALLY_VERIFIED = "partially_verified"
    REJECTED = "rejected"
    PENDING = "pending"

class Category(str, Enum):
    TECHNOLOGY = "technology"
    ARTIFICIAL_INTELLIGENCE = "artificial_intelligence"
    ENTERTAINMENT = "entertainment"
    MOVIES = "movies"
    GAMING = "gaming"
    SPORTS = "sports"
    EDUCATION = "education"
    BUSINESS = "business"
    FINANCE = "finance"
    SCIENCE = "science"
    TRAVEL = "travel"
    FOOD = "food"
    LIFESTYLE = "lifestyle"
    MUSIC = "music"
    NEWS = "news"
    COMEDY = "comedy"
    HEALTH_FITNESS = "health_and_fitness"
    OTHER = "other"

class Video(Base):
    __tablename__ = "videos"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    original_url = Column(String(2000), nullable=False, unique=True)
    thumbnail_url = Column(String(1000), nullable=True)
    creator_name = Column(String(500), nullable=True)
    source_platform = Column(String(100), nullable=True)
    category = Column(String(50), nullable=True)
    tags = Column(JSON, nullable=True)
    summary = Column(Text, nullable=True)
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_verified_at = Column(DateTime, nullable=True)
    status = Column(String(20), default="pending", nullable=False)
    verification_confidence = Column(Float, default=0.0, nullable=False)
    verified_view_count = Column(Integer, nullable=True)
    verified_like_count = Column(Integer, nullable=True)
    verified_comment_count = Column(Integer, nullable=True)
    sources = relationship("VideoSource", back_populates="video", cascade="all, delete-orphan")

class VideoSource(Base):
    """Provider/source provenance for a discovered video."""
    __tablename__ = "video_sources"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    provider_name = Column(String(100), nullable=False, index=True)
    source_url = Column(String(2000), nullable=False)
    source_metadata = Column(JSON, nullable=True)
    is_primary = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    video = relationship("Video", back_populates="sources")

class VideoMetrics(Base):
    __tablename__ = "video_metrics"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    view_count = Column(Integer, nullable=True)
    like_count = Column(Integer, nullable=True)
    comment_count = Column(Integer, nullable=True)
    share_count = Column(Integer, nullable=True)
    captured_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    source_url = Column(String(2000), nullable=True)

class VideoVerification(Base):
    __tablename__ = "video_verifications"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(20), default="pending", nullable=False)
    confidence = Column(Float, default=0.0, nullable=False)
    verified_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    url_resolves = Column(Boolean, default=False, nullable=False)
    has_video_content = Column(Boolean, default=False, nullable=False)
    thumbnail_valid = Column(Boolean, default=False, nullable=False)
    metadata_consistent = Column(Boolean, default=False, nullable=False)
    issues = Column(JSON, nullable=True)
    verification_method = Column(String(50), nullable=True)
    verification_details = Column(JSON, nullable=True)

class TrendingRanking(Base):
    __tablename__ = "trending_rankings"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    position = Column(Integer, nullable=False)
    rank_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    ranking_reason = Column(Text, nullable=True)
    score = Column(Float, nullable=True)

class ViralScore(Base):
    __tablename__ = "viral_scores"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    calculated_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    view_growth_score = Column(Float, nullable=True)
    engagement_rate_score = Column(Float, nullable=True)
    engagement_growth_score = Column(Float, nullable=True)
    recency_score = Column(Float, nullable=True)
    cross_source_score = Column(Float, nullable=True)
    topic_momentum_score = Column(Float, nullable=True)
    total_score = Column(Float, nullable=False)
    confidence = Column(Float, default=1.0, nullable=False)
    score_breakdown = Column(JSON, nullable=True)

class AIInsight(Base):
    __tablename__ = "ai_insights"
    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    insight_type = Column(String(50), nullable=False)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    confidence = Column(Float, default=1.0, nullable=False)
    related_videos = Column(JSON, nullable=True)

class DiscoveryJob(Base):
    __tablename__ = "discovery_jobs"
    class Status(str, Enum):
        PENDING = "pending"
        RUNNING = "running"
        COMPLETED = "completed"
        FAILED = "failed"
    id = Column(Integer, primary_key=True, index=True)
    job_type = Column(String(50), nullable=False)
    status = Column(String(20), default=Status.PENDING, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    result_summary = Column(JSON, nullable=True)
    provider_names = Column(JSON, nullable=True)
