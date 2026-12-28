from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.reporting.format_digest import format_daily_digest
from app.reporting.manager_chat import digest_outbound_thread_id, manager_chat_id
from app.reporting.queries import collect_digest
from app.reporting.sla import report_timezone
from app.reporting.telegram import send_manager_message_sync


def send_daily_digest(session: Session, *, day: datetime | None = None) -> bool:
    if not manager_chat_id():
        return False
    tz = report_timezone()
    target = (day or datetime.now(UTC)) - timedelta(days=1)
    snap = collect_digest(session, day=target, tz=tz)
    text = format_daily_digest(snap, title="Книги")
    return send_manager_message_sync(text=text, thread_id=digest_outbound_thread_id())


def send_today_digest(session: Session) -> bool:
    if not manager_chat_id():
        return False
    tz = report_timezone()
    snap = collect_digest(session, day=datetime.now(UTC), tz=tz)
    text = format_daily_digest(snap, title="Сегодня")
    return send_manager_message_sync(text=text, thread_id=digest_outbound_thread_id())