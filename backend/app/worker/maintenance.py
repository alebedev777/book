from datetime import UTC, datetime

from sqlalchemy import select

from app.db import SyncSession
from app.models import Order
from app.storage import delete_object


def cleanup_expired_photos() -> int:
    now = datetime.now(UTC)
    removed = 0
    with SyncSession() as session:
        rows = session.execute(
            select(Order).where(Order.expires_at.is_not(None), Order.expires_at < now, Order.photo_key.is_not(None))
        ).scalars()
        for order in rows:
            try:
                delete_object(order.photo_key)
                order.photo_key = None
                removed += 1
            except Exception:
                continue
        session.commit()
    return removed
