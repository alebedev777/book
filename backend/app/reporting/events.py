from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import DeliveryStatus, Order, OrderEvent, OrderStatus


def record_order_event(
    session: Session,
    order: Order | uuid.UUID,
    *,
    kind: str,
    status: OrderStatus | str | None = None,
    delivery_status: DeliveryStatus | str | None = None,
    error_code: str | None = None,
    meta: dict[str, Any] | None = None,
) -> None:
    order_id = order.id if isinstance(order, Order) else order
    session.add(
        OrderEvent(
            order_id=order_id,
            kind=kind,
            status=str(status.value if isinstance(status, OrderStatus) else status) if status else None,
            delivery_status=str(
                delivery_status.value if isinstance(delivery_status, DeliveryStatus) else delivery_status
            )
            if delivery_status
            else None,
            error_code=error_code,
            meta=meta,
        )
    )