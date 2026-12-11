"""Application configuration using environment variables."""
import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

load_dotenv()

class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "Viral Video Discovery Platform")
    APP_VERSION: str = os.getenv("APP_VERSION", "1.0.0")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    # Database - explicit DATABASE_URL takes precedence. Otherwise build a safely
    # escaped PostgreSQL URL from POSTGRES_* variables (supports URL-special chars).
    _database_url = os.getenv("DATABASE_URL")
    if _database_url:
        DATABASE_URL: str = _database_url
    elif os.getenv("POSTGRES_SERVER"):
        _db_user = quote_plus(os.getenv("POSTGRES_USER", "postgres"))
        _db_password = quote_plus(os.getenv("POSTGRES_PASSWORD", ""))
        _db_host = os.getenv("POSTGRES_SERVER", "db")
        _db_port = os.getenv("POSTGRES_PORT", "5432")
        _db_name = quote_plus(os.getenv("POSTGRES_DB", "viral_video_db"))
        DATABASE_URL: str = (
            f"postgresql+psycopg2://{_db_user}:{_db_password}"
            f"@{_db_host}:{_db_port}/{_db_name}"
        )
    else:
        DATABASE_URL: str = "sqlite:///./viral.db"

    # Redis
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # Celery
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND: str = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")

    # API Keys
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "")
    META_GRAPH_API_VERSION: str = os.getenv("META_GRAPH_API_VERSION", "v27.0")
    INSTAGRAM_USER_ID: str = os.getenv("INSTAGRAM_USER_ID", "")
    INSTAGRAM_HASHTAGS: list = [x.strip().lstrip("#") for x in os.getenv("INSTAGRAM_HASHTAGS", "viral,trending,reels").split(",") if x.strip()]
    FACEBOOK_PAGE_IDS: list = [x.strip() for x in os.getenv("FACEBOOK_PAGE_IDS", os.getenv("FACEBOOK_PAGE_ID", "")).split(",") if x.strip()]
    YOUTUBE_REGION_CODE: str = os.getenv("YOUTUBE_REGION_CODE", "IN")
    SOCIALCRAWL_API_KEY: str = os.getenv("SOCIALCRAWL_API_KEY", "")

    # Platform API Keys
    YOUTUBE_API_KEY: str = os.getenv("YOUTUBE_API_KEY", "")
    REDDIT_CLIENT_ID: str = os.getenv("REDDIT_CLIENT_ID", "")
    REDDIT_CLIENT_SECRET: str = os.getenv("REDDIT_CLIENT_SECRET", "")
    REDDIT_USERNAME: str = os.getenv("REDDIT_USERNAME", "")
    REDDIT_PASSWORD: str = os.getenv("REDDIT_PASSWORD", "")
    INSTAGRAM_ACCESS_TOKEN: str = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")
    INSTAGRAM_BASIC_DISPLAY_TOKEN: str = os.getenv("INSTAGRAM_BASIC_DISPLAY_TOKEN", "")
    INSTAGRAM_APP_ID: str = os.getenv("INSTAGRAM_APP_ID", "")
    INSTAGRAM_APP_SECRET: str = os.getenv("INSTAGRAM_APP_SECRET", "")
    FACEBOOK_ACCESS_TOKEN: str = os.getenv("FACEBOOK_ACCESS_TOKEN", "")
    FACEBOOK_APP_ID: str = os.getenv("FACEBOOK_APP_ID", "")
    FACEBOOK_APP_SECRET: str = os.getenv("FACEBOOK_APP_SECRET", "")
    FACEBOOK_PAGE_ID: str = os.getenv("FACEBOOK_PAGE_ID", "")
    X_BEARER_TOKEN: str = os.getenv("X_BEARER_TOKEN", "")
    VIMEO_ACCESS_TOKEN: str = os.getenv("VIMEO_ACCESS_TOKEN", "")
    PINTEREST_ACCESS_TOKEN: str = os.getenv("PINTEREST_ACCESS_TOKEN", "")
    PINTEREST_COUNTRY_CODE: str = os.getenv("PINTEREST_COUNTRY_CODE", "US")

    # API
    API_V1_STR: str = "/api/v1"

    # CORS
    BACKEND_CORS_ORIGINS: list = [x.strip() for x in os.getenv("BACKEND_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if x.strip()]

    # Cache TTL
    TRENDING_CACHE_TTL_SECONDS: int = int(os.getenv("TRENDING_CACHE_TTL_SECONDS", "300"))

    # Viral Scoring Weights
    VIEW_GROWTH_WEIGHT: float = float(os.getenv("VIEW_GROWTH_WEIGHT", "0.30"))
    ENGAGEMENT_RATE_WEIGHT: float = float(os.getenv("ENGAGEMENT_RATE_WEIGHT", "0.20"))
    ENGAGEMENT_GROWTH_WEIGHT: float = float(os.getenv("ENGAGEMENT_GROWTH_WEIGHT", "0.15"))
    RECENCY_WEIGHT: float = float(os.getenv("RECENCY_WEIGHT", "0.15"))
    CROSS_SOURCE_WEIGHT: float = float(os.getenv("CROSS_SOURCE_WEIGHT", "0.10"))
    TOPIC_MOMENTUM_WEIGHT: float = float(os.getenv("TOPIC_MOMENTUM_WEIGHT", "0.10"))

    # Video verification TTL for cache
    VIDEO_VERIFICATION_TTL_SECONDS: int = int(os.getenv("VIDEO_VERIFICATION_TTL_SECONDS", "3600"))

    # Provider Configuration
    PROVIDER_CONFIG: dict = {
        "socialcrawl": {
            "api_key": os.getenv("SOCIALCRAWL_API_KEY", ""),
            "timeout": float(os.getenv("SOCIALCRAWL_TIMEOUT", "36")),
            "max_results": int(os.getenv("SOCIALCRAWL_MAX_RESULTS", "50")),
            "max_pages": int(os.getenv("SOCIALCRAWL_MAX_PAGES", "3")),
        },
        "youtube": {
            "api_key": os.getenv("YOUTUBE_API_KEY", ""),
            "region_code": os.getenv("YOUTUBE_REGION_CODE", "IN"),
            "max_results": 20,
        },
        "reddit": {
            "client_id": os.getenv("REDDIT_CLIENT_ID", ""),
            "client_secret": os.getenv("REDDIT_CLIENT_SECRET", ""),
            "username": os.getenv("REDDIT_USERNAME", ""),
            "password": os.getenv("REDDIT_PASSWORD", ""),
            "subreddits": [
                "videos", "TikTokCringe", "youtubehaiku", "ContagiousLaughter",
                "Instant_regret", "nonononoyes", "Unexpected", "HoldMyBeer",
                "Whatcouldgowrong", "WinStupidPrizes"
            ],
            "time_filter": "day",
            "limit_per_subreddit": 5,
        },
        "instagram": {
            "access_token": os.getenv("INSTAGRAM_ACCESS_TOKEN", ""),
            "basic_display_token": os.getenv("INSTAGRAM_BASIC_DISPLAY_TOKEN", ""),
            "app_id": os.getenv("INSTAGRAM_APP_ID", ""),
            "app_secret": os.getenv("INSTAGRAM_APP_SECRET", ""),
            "user_id": os.getenv("INSTAGRAM_USER_ID", ""),
            "hashtags": [x.strip().lstrip("#") for x in os.getenv("INSTAGRAM_HASHTAGS", "viral,trending,reels").split(",") if x.strip()],
            "graph_api_version": os.getenv("META_GRAPH_API_VERSION", "v27.0"),
        },
        "facebook": {
            "access_token": os.getenv("FACEBOOK_ACCESS_TOKEN", ""),
            "app_id": os.getenv("FACEBOOK_APP_ID", ""),
            "app_secret": os.getenv("FACEBOOK_APP_SECRET", ""),
            "page_id": os.getenv("FACEBOOK_PAGE_ID", ""),
            "page_ids": [x.strip() for x in os.getenv("FACEBOOK_PUBLIC_PAGE_IDS", os.getenv("FACEBOOK_PAGE_IDS", "")).split(",") if x.strip()],
            "public_page_ids": [x.strip() for x in os.getenv("FACEBOOK_PUBLIC_PAGE_IDS", "").split(",") if x.strip()],
            "own_page_ids": [x.strip() for x in os.getenv("FACEBOOK_OWN_PAGE_IDS", os.getenv("FACEBOOK_PAGE_ID", "")).split(",") if x.strip()],
            "graph_api_version": os.getenv("META_GRAPH_API_VERSION", "v27.0"),
            "watched_pages": [
                "TED", "NationalGeographic", "NASA", "Discovery",
                "TechCrunch", "TheVerge", "Engadget", "Wired",
                "CNN", "BBCNews", "Reuters", "NYTimes"
            ],
        },
        "x": {"api_token": os.getenv("X_BEARER_TOKEN", ""), "max_results": 30},
        "vimeo": {"api_token": os.getenv("VIMEO_ACCESS_TOKEN", ""), "max_results": 30},
        "pinterest": {"api_token": os.getenv("PINTEREST_ACCESS_TOKEN", ""), "country_code": os.getenv("PINTEREST_COUNTRY_CODE", "US"), "max_results": 10},
        "dailymotion": {"max_results": 30},
        "linkedin": {"max_results": 20},
        "search_engine": {
            "timeout": 30,
            "max_results": 20,
        },
        "rss_feed": {
            "timeout": 30,
            "max_entries_per_feed": 10,
        },
        "media_news": {
            "timeout": 30,
            "max_per_source": 10,
        },
    }

settings = Settings()