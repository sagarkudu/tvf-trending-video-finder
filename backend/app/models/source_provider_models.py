"""Source provider data models."""

from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Float,
    JSON,
)
from sqlalchemy.orm import relationship
from app.db.base import Base


class SourceProvider(Base):
    """Registry of available discovery providers."""

    __tablename__ = "source_providers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    display_name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(String, default="true", nullable=False)
    priority = Column(Integer, default=100, nullable=False)
    config = Column(JSON, nullable=True)
    reliability_score = Column(Float, default=1.0, nullable=False)
    last_success_at = Column(DateTime, nullable=True)
    last_failure_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)