from datetime import UTC, datetime

from sqlalchemy.orm import Session

from sqlalchemy import select

from app.models import ACTIVE_ORDER_STATUSES, ManagerDigestState, Order
from app.reporting.manager_chat import (
    digest_outbound_thread_id,
    manager_chat_id,
    ops_queue_outbound_thread_id,
)
from app.reporting.queries import failed_count_last_hour
from app.reporting.sla import FAILED_SPIKE_PER_HOUR, stuck_order_violations
from app.reporting.telegram import send_manager_message_sync


def _dedupe(session: Session, key: str, value: str) -> bool:
    row = session.get(ManagerDigestState, key)
    if row and row.last_value == value:
        return False
    if row is None:
        row = ManagerDigestState(key=key, last_value=value)
        session.add(row)
    else:
        row.last_value = value
    session.commit()
    return True


def check_ops_alerts(session: Session) -> int:
    if not manager_chat_id():
        return 0
    sent = 0
    failed = failed_count_last_hour(session)
    if failed > FAILED_SPIKE_PER_HOUR:
        marker = f"{failed}@{datetime.now(UTC):%Y%m%d%H}"
        if _dedupe(session, "failed_spike", marker):
            text = f"🔴 Алерт: {failed} сбоев заказов за последний час"
            target = ops_queue_outbound_thread_id() or digest_outbound_thread_id()
            if send_manager_message_sync(text=text, thread_id=target):
                sent += 1
    now = datetime.now(UTC)
    critical = []
    for order in session.scalars(select(Order).where(Order.status.in_(ACTIVE_ORDER_STATUSES))):
        for hit in stuck_order_violations(order, now):
            if hit.level == "critical":
                critical.append(hit.message)
    if critical:
        body = "\n".join(f"• {line}" for line in critical[:8])
        marker = "|".join(critical[:8])
        if _dedupe(session, "stuck_critical", marker):
            text = f"🔴 Застрявшие заказы:\n{body}"
            target = ops_queue_outbound_thread_id() or digest_outbound_thread_id()
            if send_manager_message_sync(text=text, thread_id=target):
                sent += 1
    return sent