from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.reporting.charts import render_movement_chart
from app.reporting.format_period import chart_caption, format_period_digest
from app.reporting.manager_chat import digest_outbound_thread_id, manager_chat_id
from app.reporting.periods import (
    iter_days,
    iter_week_chunks,
    month_before_labeled,
    previous_calendar_month,
    previous_calendar_week,
    to_utc,
    week_before,
)
from app.reporting.queries import collect_period_report
from app.reporting.sla import report_timezone
from app.reporting.telegram import send_manager_message_sync, send_manager_photo_sync


def _send_period_report(session: Session, snap, *, title: str, chart_title: str) -> bool:
    if not manager_chat_id():
        return False
    thread = digest_outbound_thread_id()
    text = format_period_digest(snap, title=title)
    if not send_manager_message_sync(text=text, thread_id=thread):
        return False
    png = render_movement_chart(snap.trend, title=chart_title)
    return send_manager_photo_sync(
        image_bytes=png,
        caption=chart_caption(snap),
        thread_id=thread,
    )


def send_weekly_report(session: Session, *, anchor: datetime | None = None) -> bool:
    tz = report_timezone()
    bounds = previous_calendar_week(anchor or datetime.now(UTC), tz)
    prev = week_before(bounds)
    start_u, end_u = to_utc(bounds)
    p_start, p_end = to_utc(prev)
    buckets = [(to_utc(d)[0], to_utc(d)[1], d.label) for d in iter_days(bounds)]
    snap = collect_period_report(
        session,
        start_u=start_u,
        end_u=end_u,
        period_label=bounds.label,
        period_kind="week",
        prev_start_u=p_start,
        prev_end_u=p_end,
        trend_buckets=buckets,
    )
    return _send_period_report(session, snap, title="Недельный отчёт", chart_title=f"Неделя {bounds.label}")


def send_monthly_report(session: Session, *, anchor: datetime | None = None) -> bool:
    tz = report_timezone()
    bounds = previous_calendar_month(anchor or datetime.now(UTC), tz)
    prev = month_before_labeled(bounds)
    start_u, end_u = to_utc(bounds)
    p_start, p_end = to_utc(prev)
    buckets = [(to_utc(d)[0], to_utc(d)[1], d.label) for d in iter_week_chunks(bounds)]
    snap = collect_period_report(
        session,
        start_u=start_u,
        end_u=end_u,
        period_label=bounds.label,
        period_kind="month",
        prev_start_u=p_start,
        prev_end_u=p_end,
        trend_buckets=buckets,
    )
    return _send_period_report(
        session,
        snap,
        title="Месячный отчёт",
        chart_title=f"Месяц · {bounds.label}",
    )