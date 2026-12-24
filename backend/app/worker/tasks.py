import uuid

from sqlalchemy import func, select

from app.config import get_settings
from app.db import SyncSession
from app.models import Order, OrderStatus, User
from app.model_profile import use_models
from app.observability import flush_langfuse, order_trace
from app.worker.celery_app import celery_app
from app.worker.delivery import deliver_book
from app.worker.maintenance import cleanup_expired_photos as remove_expired_photos
from app.worker.pipeline import run_book_pipeline


@celery_app.task(name="app.worker.tasks.send_book_task")
def send_book_task(order_id: str) -> None:
    deliver_book(order_id)


@celery_app.task(name="app.worker.tasks.send_video_task", time_limit=1650)
def send_video_task(order_id: str, user_id: int, status_id: int | None = None, resend: bool = False) -> None:
    from app.worker.video import deliver_video

    deliver_video(order_id, user_id, status_id, resend=resend)


@celery_app.task(name="app.worker.tasks.retry_undelivered_books")
def retry_undelivered_books() -> int:
    from app.suggestions import retry_undelivered_books as enqueue_undelivered

    return enqueue_undelivered()


@celery_app.task(name="app.worker.tasks.suggest_daily_topics")
def suggest_daily_topics() -> int:
    from app.suggestions import run_daily_suggestions

    return run_daily_suggestions()


@celery_app.task(name="app.worker.tasks.generate_book_task", max_retries=0, time_limit=7200)
def generate_book_task(order_id: str) -> None:
    try:
        oid = uuid.UUID(order_id)
        with SyncSession() as session:
            # The pipeline commits generating_text before its first billable call.
            order = session.get(Order, oid, with_for_update=True)
            if not order or order.status != OrderStatus.pending:
                return
            if order.source == "subscription":
                session.get(User, order.telegram_user_id, with_for_update=True)
                working = session.scalar(select(func.count()).select_from(Order).where(
                    Order.telegram_user_id == order.telegram_user_id,
                    Order.status.in_((OrderStatus.generating_text, OrderStatus.generating_images, OrderStatus.building_pdf)),
                ))
                if working >= get_settings().rate_limit_active_orders:
                    return  # The next beat will pick up this dated issue.
            with use_models(order.model_profile), order_trace(
                order_id,
                telegram_user_id=order.telegram_user_id,
                theme_id=order.theme_id,
                style_id=order.style_id,
                child_name=order.child_name,
            ):
                run_book_pipeline(order, session)
    finally:
        flush_langfuse()


@celery_app.task(name="app.worker.tasks.cleanup_expired_photos")
def cleanup_expired_photos() -> int:
    return remove_expired_photos()


@celery_app.task(name="app.worker.tasks.family_tick")
def family_tick():
    from app.worker.schedule import tick
    tick()


@celery_app.task(name="app.worker.tasks.portrait_task", time_limit=840)
def portrait_task(child_id, key, job, index, note, models):
    from app.portraits import render_choices
    render_choices(uuid.UUID(child_id), key, job, index, note, models)
