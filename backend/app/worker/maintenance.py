from datetime import UTC, datetime
from copy import deepcopy

from sqlalchemy import select

from app.db import SyncSession
from app.models import Order, OrderStatus
from app.storage import delete_object


def cleanup_expired_photos() -> int:
    now = datetime.now(UTC)
    removed = 0
    with SyncSession() as session:
        rows = session.execute(
            select(Order).where(
                Order.expires_at.is_not(None), Order.expires_at < now,
                Order.status.in_([OrderStatus.done, OrderStatus.failed]),
            )
        ).scalars()
        for order in rows:
            try:
                if order.photo_key:
                    delete_object(order.photo_key)
                    order.photo_key = None
                    removed += 1
                context = deepcopy(order.child_context or {})
                context.pop("origin", None)
                for person in context.get("people", []):
                    person.pop("origin", None)
                    if person.get("photo_key"):
                        delete_object(person["photo_key"])
                        person["photo_key"] = None
                        removed += 1
                order.child_context = context or None
                order.expires_at = None
            except Exception:
                continue
        session.commit()
    return removed
