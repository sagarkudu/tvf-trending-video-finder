"""Celery application configuration for background tasks."""

from celery import Celery
from celery.schedules import crontab
import os
from app.core.config import settings

# Create Celery app
celery_app = Celery(
    "viral_video_discovery",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks.discovery",
        "app.workers.tasks.verification",
        "app.workers.tasks.scoring",
        "app.workers.tasks.insights",
    ],
)

# Configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour
    worker_prefetch_multiplier=4,
    worker_max_tasks_per_child=100,
    result_expires=86400,  # 24 hours
    beat_schedule={
        "discover-trending-videos-daily": {
            "task": "app.workers.tasks.discovery.run_discovery_pipeline",
            "schedule": crontab(hour=int(os.getenv("DISCOVERY_DAILY_HOUR", "8")), minute=int(os.getenv("DISCOVERY_DAILY_MINUTE", "30"))),
            "kwargs": {"limit": int(os.getenv("DISCOVERY_DAILY_LIMIT", "100"))},
        },
        "prune-expired-video-archive-daily": {
            "task": "app.workers.tasks.discovery.expire_stale_videos",
            "schedule": crontab(hour=(int(os.getenv("DISCOVERY_DAILY_HOUR", "8")) + 1) % 24, minute=0),
        },
        "verify-pending-videos": {
            "task": "app.workers.tasks.verification.verify_pending_videos",
            "schedule": 120.0,  # Every 2 minutes
        },
        "collect-fresh-video-metrics": {
            "task": "app.workers.tasks.scoring.collect_metrics",
            "schedule": 1800.0,  # Every 30 minutes; provider API support varies
        },
        "update-viral-scores": {
            "task": "app.workers.tasks.scoring.update_all_viral_scores",
            "schedule": 600.0,  # Every 10 minutes
        },
        "generate-daily-insights": {
            "task": "app.workers.tasks.insights.generate_daily_insights",
            "schedule": 86400.0,  # Once per day
        },
    },
)

# Optional: Configure logging
celery_app.conf.worker_log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
celery_app.conf.worker_task_log_format = "%(asctime)s - %(name)s [%(task_name)s(%(task_id)s)] - %(levelname)s - %(message)s"

if __name__ == "__main__":
    celery_app.start()