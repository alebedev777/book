import logging
import uuid

from sqlalchemy import update

from app.db import SyncSession
from app.models import DeliveryStatus, Order, OrderStatus
from app.order_present import send_order_book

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
    try:
        send_order_book(order)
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
