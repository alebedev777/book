"""Reserve a single dated issue under lock, dispatch committed work from the DB."""

import logging
import uuid
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select

from app.characters.service import sync_family_setup
from app.commerce.billing import refund_order_book
from app.catalog import get_class
from app.config import get_settings
from app.db import SyncSession
from app.models import GENERATING_ORDER_STATUSES, Character, DeliveryStatus, Order, OrderStatus, Subscription
from app.orders.service import freeze_context, new_order
from app.storage import delete_object
from app.reporting.events import record_order_event
from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)
THEMES = (
    "treasure-hunt",
    "pretend-play",
    "undersea-voyage",
    "toy-homes",
    "fairytale-detective",
    "friend-surprise",
    "dinosaur-expedition",
    "set-table",
)


def reserve_issue(db, period_id, cutoff):
    period = db.get(Subscription, period_id, with_for_update={"skip_locked": True})
    if not period or not period.remaining or not period.next_at or period.next_at > cutoff:
        return
    child = db.get(Character, period.character_id, with_for_update=True)
    if not child or child.telegram_user_id != period.telegram_user_id or not child.photo_key:
        return
    due = period.next_at
    tz = ZoneInfo(period.timezone)
    day = due.astimezone(tz).date()
    oid = uuid.uuid4()
    custom = period.next_theme
    avoid = set((child.context or {}).get("profile", {}).get("avoid", []))
    choices = [theme for theme in THEMES if not avoid.intersection(get_class(theme)[1].conflicts)]
    if not choices and not custom:
        logger.warning("No allowed automatic topic for subscription %s", period.id)
        return
    theme = None if custom else choices[(day.toordinal() + child.id.int) % len(choices)]
    door = "own" if custom else get_class(theme)[0].id
    order = new_order(
        order_id=oid,
        source="subscription",
        request_key=f"sub:{period.id}:{period.remaining}",
        telegram_user_id=period.telegram_user_id,
        character_id=child.id,
        theme_id=theme,
        custom_theme=custom,
        door_id=door,
        style_id=period.style_id,
        child_name=child.name,
        child_age=child.age,
        photo_key=f"orders/{oid}/photo.jpg",
        story_problem=custom,
        story_register="wonder",
        story_who=None,
        story_scene=None,
        locale="ru",
    )
    order.deliver_at = due
    period.remaining -= 1
    sync_family_setup(db, child)
    period.next_theme = None
    tomorrow = datetime.combine(day + timedelta(days=1), time.fromisoformat(period.local_time), tz)
    period.next_at = tomorrow.astimezone(UTC) if period.remaining else None
    copied = []
    try:
        freeze_context(order, child, copied)
        # Do not flood the family chat with back issues after an outage.
        order.child_context["send_to_chat"] = period.send_to_chat and due >= datetime.now(UTC) - timedelta(
            hours=4
        )
        db.add(order)
        db.commit()
    except Exception:
        db.rollback()
        for key in copied:
            delete_object(key)
        raise
    return order


def release_abandoned(db, now):
    # The generation task has a hard two-hour limit. Never repeat paid calls automatically.
    stranded = list(
        db.scalars(
            select(Order)
            .where(
                Order.status.in_(GENERATING_ORDER_STATUSES),
                Order.updated_at < now - timedelta(minutes=130),
            )
            .with_for_update(skip_locked=True)
        )
    )
    for order in stranded:
        order.status = OrderStatus.failed
        order.error_code = "worker_timeout"
        order.error_message = "Время сборки истекло. Можно повторить заказ."
        record_order_event(
            db,
            order,
            kind="error",
            status=OrderStatus.failed,
            error_code="worker_timeout",
        )
        refund_order_book(db, order)
    db.commit()


def tick():
    now = datetime.now(UTC)
    cutoff = now + timedelta(minutes=get_settings().subscription_lead_minutes)
    with SyncSession() as db:
        release_abandoned(db, now)
        ids = list(db.scalars(select(Subscription.id).where(Subscription.next_at <= cutoff)))
    for period_id in ids:
        try:
            with SyncSession() as db:
                reserve_issue(db, period_id, cutoff)
        except Exception:
            logger.exception("Could not reserve issue %s", period_id)
    with SyncSession() as db:
        pending = list(db.scalars(select(Order.id).where(Order.status == OrderStatus.pending)))
        due = list(
            db.scalars(
                select(Order.id).where(
                    Order.status == OrderStatus.done,
                    Order.delivery_status == DeliveryStatus.pending,
                    or_(Order.deliver_at.is_(None), Order.deliver_at <= now),
                )
            )
        )
        videos = db.execute(
            select(Order.id, Order.telegram_user_id).where(
                Order.video_state == "reserved", Order.updated_at < now - timedelta(minutes=2)
            )
        ).all()
    for task, ids in (("generate_book_task", pending), ("send_book_task", due)):
        for oid in ids:
            celery_app.send_task(f"app.worker.tasks.{task}", args=[str(oid)])
    for oid, uid in videos:
        celery_app.send_task("app.worker.tasks.send_video_task", args=[str(oid), uid])
