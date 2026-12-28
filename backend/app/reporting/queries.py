from __future__ import annotations

import statistics
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.commerce.billing import format_rub
from app.models import (
    ACTIVE_ORDER_STATUSES,
    ClientThread,
    DeliveryStatus,
    Order,
    OrderCostFact,
    OrderEvent,
    OrderStatus,
    Payment,
    PaymentStatus,
    PrintRequest,
    User,
)
from app.reporting.sla import PRINT_STALE, stuck_order_violations


@dataclass
class TrendBucket:
    label: str
    orders_done: int = 0
    orders_failed: int = 0
    new_users: int = 0
    revenue_test_minor: int = 0


@dataclass
class DigestSnapshot:
    period_label: str
    health: str = "green"
    orders_done: int = 0
    orders_failed: int = 0
    orders_in_flight: int = 0
    oldest_in_flight: str | None = None
    delivery_failed: int = 0
    delivery_retries: int = 0
    attention: list[str] = field(default_factory=list)
    top_theme: str | None = None
    top_theme_count: int = 0
    custom_theme_count: int = 0
    new_users: int = 0
    payments_test_count: int = 0
    payments_test_minor: int = 0
    cost_median_label: str = "Langfuse: нет данных"
    support_problems: int = 0
    support_active: int = 0
    print_stale: int = 0


@dataclass
class PeriodSnapshot(DigestSnapshot):
    period_kind: str = "range"
    prev_orders_done: int | None = None
    prev_orders_failed: int | None = None
    prev_new_users: int | None = None
    prev_payments_test_minor: int | None = None
    prev_payments_test_count: int | None = None
    top_themes: list[tuple[str, int]] = field(default_factory=list)
    trend: list[TrendBucket] = field(default_factory=list)
    orders_created: int = 0


def _count_orders(session: Session, start_u: datetime, end_u: datetime, status: OrderStatus) -> int:
    return int(
        session.scalar(
            select(func.count())
            .select_from(Order)
            .where(Order.status == status, Order.updated_at >= start_u, Order.updated_at < end_u)
        )
        or 0
    )


def _count_users(session: Session, start_u: datetime, end_u: datetime) -> int:
    return int(
        session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.created_at >= start_u, User.created_at < end_u)
        )
        or 0
    )


def _sum_test_revenue(session: Session, start_u: datetime, end_u: datetime) -> tuple[int, int]:
    count = int(
        session.scalar(
            select(func.count())
            .select_from(Payment)
            .where(
                Payment.status == PaymentStatus.paid,
                Payment.is_test.is_(True),
                Payment.paid_at >= start_u,
                Payment.paid_at < end_u,
            )
        )
        or 0
    )
    amount = int(
        session.scalar(
            select(func.sum(Payment.amount_minor))
            .select_from(Payment)
            .where(
                Payment.status == PaymentStatus.paid,
                Payment.is_test.is_(True),
                Payment.paid_at >= start_u,
                Payment.paid_at < end_u,
            )
        )
        or 0
    )
    return count, amount


def collect_trend_bucket(session: Session, start_u: datetime, end_u: datetime, label: str) -> TrendBucket:
    done = _count_orders(session, start_u, end_u, OrderStatus.done)
    failed = _count_orders(session, start_u, end_u, OrderStatus.failed)
    users = _count_users(session, start_u, end_u)
    _, revenue = _sum_test_revenue(session, start_u, end_u)
    return TrendBucket(label=label, orders_done=done, orders_failed=failed, new_users=users, revenue_test_minor=revenue)


def collect_period_digest(
    session: Session,
    *,
    start_u: datetime,
    end_u: datetime,
    period_label: str,
    include_ops: bool = True,
    include_top_themes: int = 1,
) -> DigestSnapshot:
    snap = DigestSnapshot(period_label=period_label)
    snap.orders_done = _count_orders(session, start_u, end_u, OrderStatus.done)
    snap.orders_failed = _count_orders(session, start_u, end_u, OrderStatus.failed)

    in_flight = list(session.scalars(select(Order).where(Order.status.in_(ACTIVE_ORDER_STATUSES))))
    snap.orders_in_flight = len(in_flight)
    if in_flight:
        oldest = min(o.updated_at for o in in_flight if o.updated_at)
        from app.reporting.sla import _fmt_age

        snap.oldest_in_flight = _fmt_age(datetime.now(UTC) - oldest.replace(tzinfo=UTC))

    if include_ops:
        snap.delivery_failed = int(
            session.scalar(
                select(func.count())
                .select_from(Order)
                .where(Order.status == OrderStatus.done, Order.delivery_status == DeliveryStatus.failed)
            )
            or 0
        )
        snap.delivery_retries = int(
            session.scalar(
                select(func.count())
                .select_from(Order)
                .where(Order.status == OrderStatus.done, Order.delivery_attempts > 1)
            )
            or 0
        )
        now = datetime.now(UTC)
        attention: list[str] = []
        level = "green"
        for row in session.scalars(
            select(Order)
            .where(Order.status == OrderStatus.failed, Order.updated_at >= start_u, Order.updated_at < end_u)
            .order_by(Order.updated_at.desc())
            .limit(5)
        ):
            code = row.error_code or "unknown"
            attention.append(f"failed {code} · {str(row.id)[:8]}…")
        for order in in_flight:
            for hit in stuck_order_violations(order, now):
                if hit.level == "critical":
                    level = "red"
                elif hit.level == "warning" and level != "red":
                    level = "yellow"
                if len(attention) < 5:
                    attention.append(hit.message)
        snap.print_stale = int(
            session.scalar(
                select(func.count())
                .select_from(PrintRequest)
                .where(PrintRequest.state == "sent", PrintRequest.updated_at < now - PRINT_STALE)
            )
            or 0
        )
        if snap.print_stale and len(attention) < 5:
            attention.append(f"print: {snap.print_stale} заявок без движения > 48ч")
        snap.attention = attention[:5]
        snap.health = {"green": "🟢", "yellow": "🟡", "red": "🔴"}.get(level, "🟢")

    theme_rows = session.execute(
        select(Order.theme_id, func.count())
        .where(Order.created_at >= start_u, Order.created_at < end_u, Order.theme_id.is_not(None))
        .group_by(Order.theme_id)
        .order_by(func.count().desc())
        .limit(max(1, include_top_themes))
    ).all()
    if theme_rows:
        snap.top_theme, snap.top_theme_count = theme_rows[0][0], int(theme_rows[0][1])

    snap.custom_theme_count = int(
        session.scalar(
            select(func.count())
            .select_from(Order)
            .where(Order.created_at >= start_u, Order.created_at < end_u, Order.custom_theme.is_not(None))
        )
        or 0
    )
    snap.new_users = _count_users(session, start_u, end_u)
    snap.payments_test_count, snap.payments_test_minor = _sum_test_revenue(session, start_u, end_u)

    costs = [
        float(row)
        for row in session.scalars(
            select(OrderCostFact.total_cost)
            .join(Order, Order.id == OrderCostFact.order_id)
            .where(
                Order.status == OrderStatus.done,
                Order.updated_at >= start_u,
                Order.updated_at < end_u,
                OrderCostFact.total_cost.is_not(None),
            )
        )
    ]
    if costs:
        med = statistics.median(costs)
        snap.cost_median_label = f"~{med:.2f} USD / книга (median)"

    snap.support_problems = int(
        session.scalar(select(func.count()).select_from(ClientThread).where(ClientThread.reported_problem.is_(True)))
        or 0
    )
    snap.support_active = int(
        session.scalar(select(func.count()).select_from(ClientThread).where(ClientThread.is_active.is_(True))) or 0
    )

    if snap.orders_failed and snap.health == "🟢":
        snap.health = "🟡"

    return snap


def collect_period_report(
    session: Session,
    *,
    start_u: datetime,
    end_u: datetime,
    period_label: str,
    period_kind: str,
    prev_start_u: datetime | None = None,
    prev_end_u: datetime | None = None,
    trend_buckets: list[tuple[datetime, datetime, str]],
) -> PeriodSnapshot:
    base = collect_period_digest(
        session,
        start_u=start_u,
        end_u=end_u,
        period_label=period_label,
        include_top_themes=3 if period_kind in ("week", "month") else 1,
    )
    snap = PeriodSnapshot(**asdict(base), period_kind=period_kind)
    snap.orders_created = int(
        session.scalar(
            select(func.count())
            .select_from(Order)
            .where(Order.created_at >= start_u, Order.created_at < end_u)
        )
        or 0
    )
    theme_rows = session.execute(
        select(Order.theme_id, func.count())
        .where(Order.created_at >= start_u, Order.created_at < end_u, Order.theme_id.is_not(None))
        .group_by(Order.theme_id)
        .order_by(func.count().desc())
        .limit(3)
    ).all()
    snap.top_themes = [(row[0], int(row[1])) for row in theme_rows]
    snap.trend = [
        collect_trend_bucket(session, b_start, b_end, label) for b_start, b_end, label in trend_buckets
    ]
    if prev_start_u is not None and prev_end_u is not None:
        snap.prev_orders_done = _count_orders(session, prev_start_u, prev_end_u, OrderStatus.done)
        snap.prev_orders_failed = _count_orders(session, prev_start_u, prev_end_u, OrderStatus.failed)
        snap.prev_new_users = _count_users(session, prev_start_u, prev_end_u)
        snap.prev_payments_test_count, snap.prev_payments_test_minor = _sum_test_revenue(
            session, prev_start_u, prev_end_u
        )
    return snap


def _day_bounds(day: datetime, tz: ZoneInfo) -> tuple[datetime, datetime]:
    local = day.astimezone(tz)
    start = datetime(local.year, local.month, local.day, tzinfo=tz)
    end = start + timedelta(days=1)
    return start, end


def collect_digest(
    session: Session,
    *,
    day: datetime,
    tz: ZoneInfo,
) -> DigestSnapshot:
    start, end = _day_bounds(day, tz)
    start_u, end_u = start.astimezone(UTC), end.astimezone(UTC)
    label = start.strftime("%d %b %Y")
    return collect_period_digest(session, start_u=start_u, end_u=end_u, period_label=label)


def failed_count_last_hour(session: Session) -> int:
    since = datetime.now(UTC) - timedelta(hours=1)
    return int(
        session.scalar(
            select(func.count())
            .select_from(Order)
            .where(Order.status == OrderStatus.failed, Order.updated_at >= since)
        )
        or 0
    )


def order_card(session: Session, order_id: uuid.UUID) -> str | None:
    order = session.get(Order, order_id)
    if order is None:
        return None
    events = list(
        session.scalars(
            select(OrderEvent).where(OrderEvent.order_id == order_id).order_by(OrderEvent.created_at.asc())
        )
    )
    lines = [
        f"Заказ {order.id}",
        f"status={order.status.value} delivery={order.delivery_status.value}",
        f"format={getattr(order.book_format, 'value', order.book_format)} "
        f"basis={getattr(order.book_basis, 'value', order.book_basis)} gift={order.is_gift}",
        f"user={order.telegram_user_id} theme={order.theme_id or order.custom_theme}",
    ]
    if order.error_code:
        lines.append(f"error={order.error_code}: {order.error_message or ''}")
    if events:
        lines.append("События:")
        for ev in events[-12:]:
            bit = ev.kind
            if ev.status:
                bit += f" → {ev.status}"
            if ev.delivery_status:
                bit += f" / {ev.delivery_status}"
            if ev.error_code:
                bit += f" ({ev.error_code})"
            lines.append(f"  · {ev.created_at:%Y-%m-%d %H:%M} {bit}")
    return "\n".join(lines)


def user_card(session: Session, telegram_user_id: int) -> str | None:
    user = session.get(User, telegram_user_id)
    if user is None:
        return None
    orders = list(
        session.scalars(
            select(Order)
            .where(Order.telegram_user_id == telegram_user_id)
            .order_by(Order.created_at.desc())
            .limit(8)
        )
    )
    lines = [
        f"User {telegram_user_id} @{user.username or '—'}",
        f"books_balance={user.books_balance} paid={format_rub(user.amount_paid_minor)}",
        f"gift_available={user.gift_available} free_after={user.free_after}",
        "Заказы:",
    ]
    for o in orders:
        lines.append(f"  · {str(o.id)[:8]}… {o.status.value} {o.book_format or '?'}")
    return "\n".join(lines)