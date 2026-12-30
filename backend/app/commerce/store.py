"""One server-side quote and grant path for the closed payment pilot."""

import logging
import re
import uuid
from calendar import monthrange
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError

from app.catalog import load_styles
from app.config import get_settings
from app.models import (
    Character,
    CreditLedger,
    Order,
    OrderStatus,
    Payment,
    PaymentStatus,
    Subscription,
    User,
    VideoEntry,
)

DAYS = 30
BOOK_PACKS = {"book_3": 3, "book_5": 5, "book_10": 10}
VIDEO_PACKS = {"video_1": 1, "video_5": 5, "video_10": 10}


def next_free(at: datetime) -> datetime:
    interval = get_settings().free_book_interval
    n = int(interval[1:-1])
    local = at.astimezone(ZoneInfo(get_settings().suggestion_timezone))
    if interval.endswith("D"):
        return (local + timedelta(days=n)).astimezone(UTC)
    add, month = divmod(local.month - 1 + n, 12)
    year = local.year + add
    day = min(local.day, monthrange(year, month + 1)[1])
    return local.replace(year=year, month=month + 1, day=day).astimezone(UTC)


def refresh_free(db: Session, user: User):
    if user.gift_available:
        return
    if user.free_after is None:
        # Legacy accounts can have a used gift, a pending gift or no gift history.
        last = db.scalar(
            select(Order)
            .where(
                Order.telegram_user_id == user.telegram_user_id,
                Order.is_gift,
                Order.status != OrderStatus.failed,
            )
            .order_by(Order.created_at.desc())
            .limit(1)
        )
        if last and last.status != OrderStatus.done:
            return
        if last:
            user.free_after = next_free(last.created_at)
    if not user.free_after or user.free_after <= datetime.now(UTC):
        user.gift_available = True
        user.free_after = None


def video_enabled():
    s = get_settings()
    return bool(s.book_video_enabled and s.narration_key)


def prices() -> dict[str, int]:
    s = get_settings()
    if not (s.payments_enabled and s.payments_stub):
        return {}
    values = {"single": s.single_book_price_rub, "subscription": s.subscription_month_price_rub}
    if video_enabled():
        values.update({sku: getattr(s, f"video_pack_{n}_price_rub") for sku, n in VIDEO_PACKS.items()})
    for sku, count in BOOK_PACKS.items():
        raw = getattr(s, f"book_pack_{count}_price_rub").strip()
        if raw:
            values[sku] = raw
    result = {}
    for product, raw in values.items():
        if re.fullmatch(r"[0-9]{1,8}(?:[.][0-9]{1,2})?", raw.strip()):
            amount = int(Decimal(raw) * 100)
            if 0 < amount <= 1_000_000_000:
                result[product] = amount
                continue
        logging.error("Invalid pilot price for %s", product)
    for sku, count in BOOK_PACKS.items():
        total = result.get("single", 0) * count
        if sku not in values and 0 < total <= 1_000_000_000:
            result[sku] = total
    return result


def first_date(zone: str, clock: str, now: datetime | None = None) -> datetime:
    try:
        tz = ZoneInfo(zone)
        hour = time.fromisoformat(clock)
        if hour.strftime("%H:%M") != clock:
            raise ValueError
    except (ValueError, ZoneInfoNotFoundError):
        raise AppError(422, "Проверьте время и часовой пояс.")
    cutoff = (now or datetime.now(UTC)) + timedelta(minutes=get_settings().subscription_lead_minutes)
    day = cutoff.astimezone(tz).date()
    at = datetime.combine(day, hour, tz)
    if at.astimezone(UTC) <= cutoff:
        at += timedelta(days=1)
    return at.astimezone(UTC)


def active(db, uid):
    return list(
        db.scalars(
            select(Subscription)
            .where(Subscription.telegram_user_id == uid, Subscription.remaining > 0)
            .order_by(Subscription.id)
        )
    )


def singles(db, uid):
    """Paid receipts and remaining books, oldest first. Legacy singles use spent_on."""
    remaining = Payment.pack_size + func.coalesce(func.sum(CreditLedger.delta_books), 0)
    return db.execute(
        select(Payment, remaining)
        .outerjoin(CreditLedger, CreditLedger.payment_id == Payment.id)
        .where(
            Payment.telegram_user_id == uid,
            Payment.product.in_(["single", *BOOK_PACKS]),
            Payment.status == PaymentStatus.paid,
            Payment.spent_on.is_(None),
        )
        .group_by(Payment.id)
        .having(remaining > 0)
        .order_by(Payment.paid_at, Payment.id)
    ).all()


def account(db, user):
    uid = user.telegram_user_id
    items = prices()
    counts = {}
    for payment, remaining in singles(db, uid):
        hero = payment.details["heroes"][0]
        counts[hero] = counts.get(hero, 0) + remaining
    return dict(
        failed=[
            dict(id=o.id, name=o.child_name, date=o.deliver_at)
            for o in db.scalars(
                select(Order).where(
                    Order.telegram_user_id == uid,
                    Order.source == "subscription",
                    Order.status == OrderStatus.failed,
                    Order.character_id.is_not(None),
                )
            )
        ],
        prices=items,
        discount=get_settings().second_hero_discount_percent,
        free_after=user.free_after,
        interval=get_settings().free_book_interval,
        video_balance=user.video_balance,
        video_enabled=video_enabled(),
        singles=list(counts),
        book_counts=counts,
        subscriptions=[
            dict(
                id=s.id,
                hero=s.character_id,
                remaining=s.remaining,
                next_at=s.next_at,
                clock=s.local_time,
                zone=s.timezone,
                style=s.style_id,
                theme=s.next_theme,
                send=s.send_to_chat,
            )
            for s in active(db, uid)
        ],
    )


def offer(db, uid, product, heroes, zone, clock):
    price = prices().get(product)
    if price is None:
        raise AppError(409, "Покупка сейчас недоступна.")
    if product in VIDEO_PACKS:
        return price, {"heroes": []}
    if len(heroes) not in (1, 2) or len(set(heroes)) != len(heroes):
        raise AppError(422, "Выберите разных героев.")
    for hero in heroes:
        child = db.get(Character, uuid.UUID(hero))
        if not child or child.telegram_user_id != uid:
            raise AppError(404, "Герой не найден.")
    if product == "single" or product in BOOK_PACKS:
        if len(heroes) != 1:
            raise AppError(422, "Для книги выберите одного героя.")
        return price, {"heroes": heroes}
    periods = active(db, uid)
    if len(periods) + len(heroes) > 2 or any(str(s.character_id) in heroes for s in periods):
        raise AppError(409, "Проверьте действующие подписки. Продлить можно после последнего выпуска.")
    count = DAYS
    if periods:
        current = periods[0]
        zone, clock, count = current.timezone, current.local_time, current.remaining
        if not current.next_at or current.next_at < first_date(zone, clock):
            raise AppError(409, "Завершите настройку первого героя или дождитесь ближайшего выпуска.")
    start = periods[0].next_at if periods else first_date(zone, clock)
    discount = get_settings().second_hero_discount_percent if periods or len(heroes) == 2 else 0
    base = 0 if periods else price
    if periods or len(heroes) == 2:
        base += (price * (100 - discount) * count + 1500) // 3000
    return base, dict(
        heroes=heroes,
        count=count,
        zone=zone,
        clock=clock,
        discount=discount,
        start=start.isoformat(),
        joined=str(periods[0].id) if periods else None,
    )


def purchase(db, uid, payment_id):
    user = db.get(User, uid, with_for_update=True, populate_existing=True)
    p = db.get(Payment, payment_id, with_for_update=True)
    if not user or not p or p.telegram_user_id != uid or p.provider != "pilot" or not p.product:
        raise AppError(404, "Предложение не найдено.")
    if p.status == PaymentStatus.paid:
        return
    d = p.details
    price, current = offer(db, uid, p.product, d["heroes"], d.get("zone"), d.get("clock"))
    now = datetime.now(UTC)
    if (
        p.status != PaymentStatus.pending
        or current != d
        or price != p.amount_minor
        or now - p.created_at > timedelta(minutes=15)
    ):
        raise AppError(409, "Условия изменились. Проверьте сумму ещё раз.")
    p.status, p.paid_at = PaymentStatus.paid, now
    p.is_test = get_settings().payments_stub
    if p.product in VIDEO_PACKS:
        units = VIDEO_PACKS[p.product]
        user.video_balance += units
        db.add(VideoEntry(telegram_user_id=uid, payment_id=p.id, delta=units, reason="purchase"))
    elif p.product == "subscription":
        for hero in d["heroes"]:
            db.add(
                Subscription(
                    telegram_user_id=uid,
                    character_id=uuid.UUID(hero),
                    payment_id=p.id,
                    style_id="watercolor",
                    timezone=d["zone"],
                    local_time=d["clock"],
                    remaining=d["count"],
                )
            )
    if p.product == "subscription" or p.product == "single" or p.product in BOOK_PACKS:
        for hero in d["heroes"]:
            child = db.get(Character, uuid.UUID(hero))
            if child:
                child.family_setup_open = True
    # Book purchases are consumed by reserve_order_book.
    db.flush()


def require_style(style):
    if style not in {s.id for s in load_styles()}:
        raise AppError(422, "Выберите стиль из списка.")
