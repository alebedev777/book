import logging
import uuid

from sqlalchemy import update

from app.bot_notify import send_book_to_user_sync
from app.db import SyncSession
from app.models import DeliveryStatus, Order, OrderStatus
from app.storage import download_bytes

logger = logging.getLogger(__name__)
MAX_DELIVERY_ATTEMPTS = 8


def deliver_book(order_id: str) -> None:
    try:
        oid = uuid.UUID(order_id)
    except ValueError:
        return
    with SyncSession() as session:
        claimed = session.execute(
            update(Order)
            .where(
                Order.id == oid,
                Order.status == OrderStatus.done,
                Order.delivery_status != DeliveryStatus.sent,
                Order.delivery_attempts < MAX_DELIVERY_ATTEMPTS,
            )
            .values(
                delivery_status=DeliveryStatus.sending,
                delivery_attempts=Order.delivery_attempts + 1,
            )
        )
        if claimed.rowcount != 1:
            session.rollback()
            return
        session.commit()
        order = session.get(Order, oid)
        if order is None or not order.pdf_key:
            return
        video_order_id = None
        title = "Книга"
        adult_note = ""
        if isinstance(order.story_json, dict):
            if order.story_json.get("pages"):
                video_order_id = str(oid)
            if order.story_json.get("title"):
                title = str(order.story_json["title"])
            if order.story_json.get("adult_note"):
                adult_note = str(order.story_json["adult_note"])
        pdf_key = order.pdf_key
        preview_keys = list(order.preview_keys or [])
        user_id = order.telegram_user_id
        gift = order.is_gift
    try:
        pdf_bytes = download_bytes(pdf_key)
        previews: list[bytes] = []
        for key in preview_keys[:4]:
            try:
                previews.append(download_bytes(key))
            except Exception:
                logger.exception("preview download failed key=%s", key)
        send_book_to_user_sync(
            telegram_user_id=user_id,
            pdf_bytes=pdf_bytes,
            title=title,
            adult_note=adult_note,
            preview_images=previews,
            order_id=video_order_id,
            gift=gift,
        )
    except Exception:
        logger.exception("book delivery failed order=%s", order_id)
        with SyncSession() as session:
            order = session.get(Order, oid)
            if order is not None and order.delivery_status != DeliveryStatus.sent:
                order.delivery_status = DeliveryStatus.failed
                session.commit()
        return
    with SyncSession() as session:
        order = session.get(Order, oid)
        if order is not None:
            order.delivery_status = DeliveryStatus.sent
            session.commit()
