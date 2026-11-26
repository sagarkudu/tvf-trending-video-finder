"""Application configuration using environment variables."""
import os

class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "Viral Video Discovery Platform")
    APP_VERSION: str = os.getenv("APP_VERSION", "1.0.0")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    
    # Database - supports both SQLite (dev) and PostgreSQL (prod)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./viral.db")
    
    # Redis
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # Celery
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND: str = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")
    
    # API Keys
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me-in-production")
    
    # API
    API_V1_STR: str = "/api/v1"
    
    # CORS
    BACKEND_CORS_ORIGINS: list = [
        "http://localhost:3000",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8000",
    ]
    
    # Cache TTL
    TRENDING_CACHE_TTL_SECONDS: int = int(os.getenv("TRENDING_CACHE_TTL_SECONDS", "300"))

settings = Settings()
