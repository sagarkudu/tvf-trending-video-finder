"""Database setup and session management."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base
from typing import Generator
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)

engine = None
SessionLocal = None

def get_engine():
    """Get or create database engine."""
    global engine
    if engine is None:
        engine = create_engine(
            settings.DATABASE_URL,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
        )
    return engine

def get_session_local():
    """Get or create session maker."""
    global SessionLocal
    if SessionLocal is None:
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=get_engine())
    return SessionLocal

Base = declarative_base()

def get_db() -> Generator:
    """Dependency for getting database session."""
    db = get_session_local()()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """Initialize database - create tables if they don't exist."""
    logger.info("Initializing database tables...")
    from app.models import video_models
    Base.metadata.create_all(bind=get_engine())
    logger.info("Database tables created successfully")