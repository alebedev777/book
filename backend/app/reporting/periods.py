"""Календарные границы отчётов в таймзоне менеджмента."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class PeriodBounds:
    start: datetime
    end: datetime
    label: str


def _local_day(anchor: datetime, tz: ZoneInfo) -> datetime:
    local = anchor.astimezone(tz)
    return datetime(local.year, local.month, local.day, tzinfo=tz)


def previous_calendar_day(anchor: datetime, tz: ZoneInfo) -> PeriodBounds:
    local = _local_day(anchor, tz) - timedelta(days=1)
    end = local + timedelta(days=1)
    label = local.strftime("%d %b %Y")
    return PeriodBounds(local, end, label)


def previous_calendar_week(anchor: datetime, tz: ZoneInfo) -> PeriodBounds:
    """Прошлая полная неделя пн–вс (ISO)."""
    local = _local_day(anchor, tz)
    this_monday = local - timedelta(days=local.weekday())
    start = this_monday - timedelta(days=7)
    end = this_monday
    label = f"{start.strftime('%d %b')} – {(end - timedelta(days=1)).strftime('%d %b %Y')}"
    return PeriodBounds(start, end, label)


def week_before(bounds: PeriodBounds) -> PeriodBounds:
    delta = bounds.end - bounds.start
    start = bounds.start - delta
    end = bounds.start
    label = f"{start.strftime('%d %b')} – {(end - timedelta(days=1)).strftime('%d %b %Y')}"
    return PeriodBounds(start, end, label)


def previous_calendar_month(anchor: datetime, tz: ZoneInfo) -> PeriodBounds:
    local = _local_day(anchor, tz)
    first_this = datetime(local.year, local.month, 1, tzinfo=tz)
    end = first_this
    if local.month == 1:
        start = datetime(local.year - 1, 12, 1, tzinfo=tz)
    else:
        start = datetime(local.year, local.month - 1, 1, tzinfo=tz)
    month_names = (
        "январь",
        "февраль",
        "март",
        "апрель",
        "май",
        "июнь",
        "июль",
        "август",
        "сентябрь",
        "октябрь",
        "ноябрь",
        "декабрь",
    )
    label = f"{month_names[start.month - 1]} {start.year}"
    return PeriodBounds(start, end, label)


def month_before(bounds: PeriodBounds) -> PeriodBounds:
    start = bounds.start
    if start.month == 1:
        prev_start = datetime(start.year - 1, 12, 1, tzinfo=start.tzinfo)
    else:
        prev_start = datetime(start.year, start.month - 1, 1, tzinfo=start.tzinfo)
    return PeriodBounds(prev_start, start, bounds.label)  # label filled by caller


def month_before_labeled(bounds: PeriodBounds) -> PeriodBounds:
    prev = month_before(bounds)
    month_names = (
        "январь",
        "февраль",
        "март",
        "апрель",
        "май",
        "июнь",
        "июль",
        "август",
        "сентябрь",
        "октябрь",
        "ноябрь",
        "декабрь",
    )
    label = f"{month_names[prev.start.month - 1]} {prev.start.year}"
    return PeriodBounds(prev.start, prev.end, label)


def to_utc(bounds: PeriodBounds) -> tuple[datetime, datetime]:
    return bounds.start.astimezone(UTC), bounds.end.astimezone(UTC)


def iter_days(bounds: PeriodBounds) -> list[PeriodBounds]:
    out: list[PeriodBounds] = []
    day = bounds.start
    tz = bounds.start.tzinfo
    while day < bounds.end:
        nxt = day + timedelta(days=1)
        out.append(PeriodBounds(day, nxt, day.strftime("%d.%m")))
        day = nxt
    return out


def iter_week_chunks(bounds: PeriodBounds) -> list[PeriodBounds]:
    """Недельные отрезки внутри месяца (или любого диапазона), подпись «Нед N»."""
    out: list[PeriodBounds] = []
    cursor = bounds.start
    index = 1
    while cursor < bounds.end:
        chunk_end = min(cursor + timedelta(days=7), bounds.end)
        out.append(PeriodBounds(cursor, chunk_end, f"Нед {index}"))
        cursor = chunk_end
        index += 1
    return out