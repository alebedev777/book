import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import update, or_

from app.db import SyncSession
from app.models import DeliveryStatus, Order, OrderStatus
from app.orders.present import send_order_book
from app.reporting.events import record_order_event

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
                or_(Order.deliver_at.is_(None), Order.deliver_at <= datetime.now(UTC)),
                or_(Order.delivery_status.in_((DeliveryStatus.pending, DeliveryStatus.failed)),
                    (Order.delivery_status == DeliveryStatus.sending)
                    & (Order.updated_at < datetime.now(UTC) - timedelta(minutes=5))),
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
        order = session.get(Order, oid)
        if order is not None:
            record_order_event(session, order, kind="delivery", delivery_status=DeliveryStatus.sending)
        session.commit()
        order = session.get(Order, oid)
        if order is None or not order.pdf_key:
            return
    try:
        send_order_book(order)
    except Exception:
        logger.exception("book delivery failed order=%s", order_id)
        with SyncSession() as session:
            order = session.get(Order, oid)
            if order is not None and order.delivery_status != DeliveryStatus.sent:
                order.delivery_status = DeliveryStatus.failed
                record_order_event(session, order, kind="delivery", delivery_status=DeliveryStatus.failed)
                session.commit()
        return
    with SyncSession() as session:
        order = session.get(Order, oid)
        if order is not None:
            order.delivery_status = DeliveryStatus.sent
            record_order_event(session, order, kind="delivery", delivery_status=DeliveryStatus.sent)
            session.commit()
