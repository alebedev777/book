from celery import Celery
from celery.schedules import crontab

from app.config import get_settings
from app.observability import configure_langfuse

settings = get_settings()
configure_langfuse()

celery_app = Celery(
    "book",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.worker.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone=settings.suggestion_timezone,
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "family-schedule": {"task": "app.worker.tasks.family_tick", "schedule": 60.0},
        "cleanup-expired-photos": {
            "task": "app.worker.tasks.cleanup_expired_photos",
            "schedule": crontab(hour=3, minute=0),
        },
        "retry-undelivered-books": {
            "task": "app.worker.tasks.retry_undelivered_books",
            "schedule": crontab(minute="*/5"),
        },
        "suggest-daily-topics": {
            "task": "app.worker.tasks.suggest_daily_topics",
            "schedule": crontab(hour=settings.suggestion_hour, minute=0),
        },
        "manager-daily-digest": {
            "task": "app.worker.tasks.send_daily_manager_digest",
            "schedule": crontab(hour=settings.manager_digest_hour, minute=0),
        },
        "manager-weekly-report": {
            "task": "app.worker.tasks.send_weekly_manager_report",
            "schedule": crontab(
                hour=settings.manager_weekly_hour,
                minute=settings.manager_weekly_minute,
                day_of_week=1,
            ),
        },
        "manager-monthly-report": {
            "task": "app.worker.tasks.send_monthly_manager_report",
            "schedule": crontab(
                hour=settings.manager_monthly_hour,
                minute=settings.manager_monthly_minute,
                day_of_month=1,
            ),
        },
        "manager-ops-alerts": {
            "task": "app.worker.tasks.check_ops_alerts",
            "schedule": crontab(minute="*/15"),
        },
        "sync-order-costs": {
            "task": "app.worker.tasks.sync_order_costs",
            "schedule": crontab(hour=4, minute=0),
        },
    },
)