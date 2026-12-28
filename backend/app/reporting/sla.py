from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.models import ACTIVE_ORDER_STATUSES, GENERATING_ORDER_STATUSES, Order, OrderStatus

PENDING_WARN = timedelta(minutes=30)
GENERATING_WARN = timedelta(hours=2)
GENERATING_CRIT = timedelta(hours=6)
PRINT_STALE = timedelta(hours=48)
FAILED_SPIKE_PER_HOUR = 3


@dataclass(frozen=True)
class SlaViolation:
    level: str
    order_id: str
    message: str


def _age(now: datetime, moment: datetime | None) -> timedelta:
    if moment is None:
        return timedelta()
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=now.tzinfo)
    return now - moment


def stuck_order_violations(order: Order, now: datetime) -> list[SlaViolation]:
    oid = str(order.id)
    short = oid[:8]
    age = _age(now, order.updated_at)
    if order.status == OrderStatus.pending and age > PENDING_WARN:
        return [SlaViolation("warning", oid, f"pending {short} · {_fmt_age(age)}")]
    if order.status in GENERATING_ORDER_STATUSES:
        if age > GENERATING_CRIT:
            return [SlaViolation("critical", oid, f"{order.status.value} {short} · {_fmt_age(age)}")]
        if age > GENERATING_WARN:
            return [SlaViolation("warning", oid, f"{order.status.value} {short} · {_fmt_age(age)}")]
    return []


def _fmt_age(age: timedelta) -> str:
    minutes = int(age.total_seconds() // 60)
    if minutes < 60:
        return f"{minutes}м"
    hours, rem = divmod(minutes, 60)
    if hours < 48:
        return f"{hours}ч {rem}м"
    days, hours = divmod(hours, 24)
    return f"{days}д {hours}ч"


def report_timezone() -> ZoneInfo:
    try:
        return ZoneInfo(get_settings().suggestion_timezone)
    except Exception:
        return ZoneInfo("Europe/Moscow")