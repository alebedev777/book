import uuid
from asyncio import to_thread
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db
from app.models import (
    Character,
    Order,
    OrderStatus,
    Payment,
    PaymentStatus,
    Subscription,
    User,
)
from app.moderation import moderate_text
from app.orders_service import freeze_context
from app.store import BOOK_PACKS, VIDEO_PACKS, account, first_date, offer, purchase, require_style
from app.telegram_auth import validate_init_data

router = APIRouter(prefix="/api", tags=["store"])


def identity(init_data: str = Form(...)):
    return validate_init_data(init_data, get_settings().bot_token)["telegram_user_id"]


@router.post("/offers")
async def quote(
    product: str = Form(...),
    heroes: list[uuid.UUID] = Form([]),
    zone: str = Form("Europe/Moscow"),
    clock: str = Form("19:00"),
    uid: int = Depends(identity),
    db: AsyncSession = Depends(get_db),
):
    if not await db.get(User, uid):
        raise HTTPException(404, "Откройте приложение заново.")
    amount, details = await db.run_sync(offer, uid, product, [str(h) for h in heroes], zone, clock)
    payment = Payment(
        telegram_user_id=uid,
        provider="pilot",
        product=product,
        amount_minor=amount,
        pack_size=BOOK_PACKS.get(product, VIDEO_PACKS.get(product, len(heroes))),
        details=details,
        status=PaymentStatus.pending,
    )
    db.add(payment)
    await db.commit()
    return {"id": payment.id, "amount": amount, **details}


@router.post("/offers/{payment_id}/buy")
async def buy(payment_id: uuid.UUID, uid: int = Depends(identity), db: AsyncSession = Depends(get_db)):
    await db.run_sync(purchase, uid, payment_id)
    await db.commit()
    return await db.run_sync(account, await db.get(User, uid))


@router.post("/subscriptions/{period_id}")
async def configure(
    period_id: uuid.UUID,
    style: str = Form(...),
    clock: str = Form(...),
    zone: str = Form(...),
    theme: str = Form("", max_length=500),
    send: bool = Form(True),
    uid: int = Depends(identity),
    db: AsyncSession = Depends(get_db),
):
    require_style(style)
    period = await db.get(Subscription, period_id)
    if not period or period.telegram_user_id != uid or not period.remaining:
        raise HTTPException(404, "Период завершён или не найден.")
    if theme.strip() and get_settings().moderate_custom_themes:
        try:
            await to_thread(moderate_text, theme)
        except ValueError:
            raise HTTPException(422, "Выберите другую тему.")
    user = await db.get(User, uid, with_for_update=True)
    period = await db.get(Subscription, period_id, with_for_update=True, populate_existing=True)
    if not period or period.telegram_user_id != uid or not period.remaining:
        raise HTTPException(404, "Период завершён или не найден.")
    child = await db.get(Character, period.character_id)
    if not child or not child.photo_key:
        raise HTTPException(409, "Проверьте фото героя.")
    start = first_date(zone, clock)
    if not period.next_at:
        if period.timezone != zone:
            raise HTTPException(409, "Проверьте часовой пояс подписки.")
        # A renewal cannot create a second release on today's local date.
        previous = await db.scalar(
            select(Order.deliver_at)
            .where(Order.character_id == period.character_id, Order.source == "subscription")
            .order_by(Order.deliver_at.desc())
            .limit(1)
        )
        tz = ZoneInfo(zone)
        if previous and start.astimezone(tz).date() <= previous.astimezone(tz).date():
            start = (start.astimezone(tz) + timedelta(days=1)).astimezone(UTC)
    if period.next_at:
        if period.next_at <= datetime.now(UTC) + timedelta(minutes=get_settings().subscription_lead_minutes):
            raise HTTPException(409, "Уже готовим выпуск. Обновите расписание через минуту.")
        if period.timezone != zone:
            raise HTTPException(409, "Для смены часового пояса обратитесь в поддержку.")
        if period.local_time == clock:
            start = period.next_at
        else:
            tz = ZoneInfo(zone)
            if start.astimezone(tz).date() < period.next_at.astimezone(tz).date():
                start = (start.astimezone(tz) + timedelta(days=1)).astimezone(UTC)
    period.local_time, period.timezone, period.next_at = clock, zone, start
    period.style_id, period.next_theme, period.send_to_chat = style, theme.strip() or None, send
    await db.commit()
    return await db.run_sync(account, user)


@router.post("/subscriptions/retry/{order_id}")
async def retry_issue(order_id: uuid.UUID, uid: int = Depends(identity), db: AsyncSession = Depends(get_db)):
    user = await db.get(User, uid, with_for_update=True)
    order = await db.get(Order, order_id, with_for_update=True)
    if not order or order.telegram_user_id != uid or order.source != "subscription":
        raise HTTPException(404, "Выпуск не найден.")
    if order.status == OrderStatus.failed:
        child = await db.get(Character, order.character_id, with_for_update=True)
        if not child or child.telegram_user_id != uid:
            raise HTTPException(409, "Проверьте карточку героя.")
        send = (order.child_context or {}).get("send_to_chat", True)
        order.expires_at = datetime.now(UTC) + timedelta(days=get_settings().photo_ttl_days)
        order.photo_key = f"orders/{order.id}/photo.jpg"
        await to_thread(freeze_context, order, child, [])
        order.child_context["send_to_chat"] = send
        order.status, order.error_code, order.error_message = OrderStatus.pending, None, None
        order.progress_percent = 0
        await db.commit()
    return await db.run_sync(account, user)
