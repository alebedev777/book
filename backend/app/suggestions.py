import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.bot_notify import pack_keyboard, send_text_sync, webapp_keyboard
from app.config import get_settings
from app.db import SyncSession
from app.insights import propose_topic, refresh_profile
from app.models import DeliveryStatus, Order, OrderStatus, User

logger = logging.getLogger(__name__)


def suggestion_text(topic: str, why: str, balance: int) -> str:
    text = f"Можно собрать новую книгу: {topic}\n\n{why}"
    if balance <= 0:
        return (
            text
            + "\n\nСейчас на балансе нет книг. Можно купить пакет — и сразу сделать эту историю."
        )
    n = abs(balance) % 100
    n1 = n % 10
    if 11 <= n <= 14:
        noun = "книг"
    elif n1 == 1:
        noun = "книга"
    elif n1 in (2, 3, 4):
        noun = "книги"
    else:
        noun = "книг"
    return text + f"\n\nНа балансе {balance} {noun}. Можно открыть мастер и собрать её."


def run_daily_suggestions() -> int:
    settings = get_settings()
    tz = ZoneInfo(settings.suggestion_timezone)
    today = datetime.now(tz).date()
    with SyncSession() as session:
        user_ids = list(
            session.scalars(
                select(Order.telegram_user_id).where(Order.status == OrderStatus.done).distinct()
            ).all()
        )
    sent = 0
    for user_id in user_ids:
        try:
            if _suggest_one(int(user_id), today, tz):
                sent += 1
        except Exception:
            logger.exception("suggestion failed user=%s", user_id)
    return sent


def _suggest_one(user_id: int, today, tz: ZoneInfo) -> bool:
    settings = get_settings()
    with SyncSession() as session:
        profile = refresh_profile(session, user_id)
        if profile.last_suggestion_at is not None:
            local = profile.last_suggestion_at.astimezone(tz)
            if local.date() == today:
                session.rollback()
                return False
        user = session.get(User, user_id)
        if user is None:
            session.rollback()
            return False
        child_name = session.scalar(
            select(Order.child_name)
            .where(Order.telegram_user_id == user_id, Order.status == OrderStatus.done)
            .order_by(Order.created_at.desc())
        )
        topic, why = propose_topic(profile, child_name or "")
        balance = user.books_balance
        text = suggestion_text(topic, why, balance)
        markup = pack_keyboard() if balance <= 0 else webapp_keyboard(settings.mini_app_url)
        send_text_sync(telegram_user_id=user_id, text=text, reply_markup=markup)
        profile.last_suggestion_at = datetime.now(tz)
        profile.last_suggestion_text = f"{topic}\n{why}"[:2000]
        session.commit()
        return True


def retry_undelivered_books() -> int:
    from datetime import UTC, timedelta

    stale = datetime.now(UTC) - timedelta(minutes=5)
    with SyncSession() as session:
        order_ids = list(
            session.scalars(
                select(Order.id).where(
                    Order.status == OrderStatus.done,
                    Order.pdf_key.is_not(None),
                    Order.delivery_attempts < 8,
                    Order.delivery_status.in_(
                        (DeliveryStatus.pending, DeliveryStatus.failed, DeliveryStatus.sending)
                    ),
                    Order.updated_at < stale,
                )
            ).all()
        )
    from app.worker.celery_app import celery_app

    for order_id in order_ids:
        celery_app.send_task("app.worker.tasks.send_book_task", args=[str(order_id)])
    return len(order_ids)
