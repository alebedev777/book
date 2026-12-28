"""Синхронизация себестоимости заказов из Langfuse (session_id = order_id)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Order, OrderCostFact, OrderStatus
from app.observability import configure_langfuse

logger = logging.getLogger(__name__)


def _base_url() -> str | None:
    settings = get_settings()
    if not configure_langfuse():
        return None
    raw = (settings.langfuse_base_url or "").strip().rstrip("/")
    return raw or None


def _auth_header() -> dict[str, str] | None:
    settings = get_settings()
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        return None
    import base64

    token = base64.b64encode(
        f"{settings.langfuse_public_key}:{settings.langfuse_secret_key}".encode()
    ).decode()
    return {"Authorization": f"Basic {token}"}


def fetch_trace_cost(session_id: str) -> Decimal | None:
    base = _base_url()
    headers = _auth_header()
    if not base or not headers:
        return None
    url = f"{base}/api/public/traces"
    try:
        with httpx.Client(timeout=30) as client:
            response = client.get(url, params={"sessionId": session_id, "limit": 5}, headers=headers)
            if response.status_code == 404:
                return None
            response.raise_for_status()
            payload = response.json()
    except Exception:
        logger.debug("langfuse trace lookup failed session=%s", session_id, exc_info=True)
        return None
    data = payload.get("data") if isinstance(payload, dict) else None
    if not data:
        return None
    total = Decimal("0")
    found = False
    for trace in data:
        cost = trace.get("totalCost")
        if cost is None:
            continue
        try:
            total += Decimal(str(cost))
            found = True
        except Exception:
            continue
    return total if found else None


def sync_recent_order_costs(session: Session, *, days: int = 14) -> int:
    since = datetime.now(UTC) - timedelta(days=days)
    rows = list(
        session.scalars(
            select(Order)
            .where(
                Order.status == OrderStatus.done,
                Order.updated_at >= since,
            )
            .order_by(Order.updated_at.desc())
            .limit(200)
        )
    )
    updated = 0
    for order in rows:
        existing = session.get(OrderCostFact, order.id)
        if existing and existing.total_cost is not None:
            continue
        cost = fetch_trace_cost(str(order.id))
        if cost is None:
            continue
        if existing:
            existing.total_cost = cost
            existing.synced_at = datetime.now(UTC)
        else:
            session.add(OrderCostFact(order_id=order.id, total_cost=cost))
        updated += 1
    if updated:
        session.commit()
    return updated