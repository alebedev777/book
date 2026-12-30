import logging
import uuid
from asyncio import to_thread
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import init_auth_form, telegram_id_form
from app.telegram.notify import send_book_to_user_sync
from app.support.threads import send_file_to_topic, send_to_topic
from app.db import get_db
from app.models import Order, OrderStatus, PrintRequest, User, VideoEntry
from app.orders.present import book_title, get_order_for_user, published
from app.storage import download_bytes
from app.commerce.store import video_enabled
from app.worker.video_queue import enqueue_video
from app.worker.tasks import send_video_task
from app.messaging.constants import PRINT_PDF_NOTE, PRINT_PDF_TITLE
from app.reporting.manager_chat import manager_chat_id, ops_print_outbound_thread_id
from app.reporting.telegram import send_manager_message_sync

router = APIRouter(prefix="/api", tags=["book extras"])


async def ready(db, uid, oid):
    order = await get_order_for_user(db, oid, uid)
    if not order or order.telegram_user_id != uid or order.status != OrderStatus.done or not order.pdf_key:
        raise HTTPException(404, "Книга недоступна.")
    return order


@router.post("/videos")
async def videos(
    books: list[uuid.UUID] = Form(...), uid: int = Depends(telegram_id_form), db: AsyncSession = Depends(get_db)
):
    if not video_enabled():
        raise HTTPException(409, "Озвучка временно недоступна.")
    user = await db.get(User, uid, with_for_update=True)
    ids = set(books)
    if not ids or len(ids) > 100 or not user:
        raise HTTPException(422, "Выберите до 100 книг.")
    selected = list(
        await db.scalars(
            select(Order)
            .where(
                Order.telegram_user_id == uid,
                Order.id.in_(ids),
                Order.status == OrderStatus.done,
                published(),
            )
            .order_by(Order.id)
            .with_for_update()
        )
    )
    if len(selected) != len(ids) or any(not (o.story_json or {}).get("pages") for o in selected):
        raise HTTPException(404, "Проверьте выбранные книги.")
    if any(not o.source and o.video_state is None for o in selected):
        raise HTTPException(409, "Сначала обновите библиотеку для проверки готовых видео.")
    new = [o for o in selected if o.video_state in (None, "new")]
    if len(new) > user.video_balance:
        raise HTTPException(409, "Не хватает озвучек. Измените выбор или купите пакет.")
    user.video_balance -= len(new)
    for order in new:
        order.video_state = "reserved"
        db.add(VideoEntry(telegram_user_id=uid, delta=-1, reason="reserve", order_id=order.id))
    await db.commit()
    for order in selected:
        if order not in new and (len(ids) != 1 or order.video_state != "ready"):
            continue
        try:
            if order in new:
                await enqueue_video(order.id, uid)
            else:
                send_video_task.apply_async(args=[str(order.id), uid, None, True], retry=False)
        except Exception:
            if order.video_state == "ready":
                raise HTTPException(503, "Не удалось отправить. Повторите ещё раз.")
            logging.exception("Video will be dispatched by beat")
    return {"balance": user.video_balance, "reserved": len(new)}


@router.post("/orders/{oid}/print-pdf")
async def print_pdf(oid: uuid.UUID, uid: int = Depends(telegram_id_form), db: AsyncSession = Depends(get_db)):
    order = await ready(db, uid, oid)
    try:
        data = await to_thread(download_bytes, order.print_key or order.pdf_key)
        await to_thread(
            send_book_to_user_sync,
            telegram_user_id=uid,
            pdf_bytes=data,
            title=PRINT_PDF_TITLE.format(title=book_title(order)),
            thumbnail=None,
            adult_note=PRINT_PDF_NOTE,
        )
    except Exception:
        raise HTTPException(502, "Не удалось отправить PDF в чат.")
    return {"ok": True}


@router.post("/orders/{oid}/print")
async def request_print(
    oid: uuid.UUID,
    copies: int = Form(..., ge=1),
    city: str = Form(..., max_length=120),
    binding: Literal["Твёрдый", "Мягкий", "Подобрать"] = Form(...),
    wishes: str = Form("", max_length=600),
    auth: dict = Depends(init_auth_form),
    db: AsyncSession = Depends(get_db),
):
    uid = auth["telegram_user_id"]
    await db.get(User, uid, with_for_update=True)
    order = await ready(db, uid, oid)
    if not city.strip():
        raise HTTPException(422, "Укажите город.")
    form = dict(copies=copies, city=city.strip(), binding=binding, wishes=wishes.strip())
    row = await db.scalar(
        select(PrintRequest)
        .where(PrintRequest.order_id == oid, PrintRequest.form == form)
        .order_by(PrintRequest.updated_at.desc())
        .limit(1)
    )
    if row and row.state == "sent":
        return {"number": row.id.hex[:8]}
    if row and row.state == "sending" and row.updated_at > datetime.now(UTC) - timedelta(minutes=3):
        raise HTTPException(409, "Заявка уже отправляется.")
    if not row:
        row = PrintRequest(order_id=oid, form=form)
        db.add(row)
    row.state = "sending"
    row.updated_at = datetime.now(UTC)
    await db.commit()
    row_id = row.id
    number = row.id.hex[:8]
    card = (
        f"Печать №{number} · заказ {oid}\nЭкземпляров — {copies}\nГород — {city.strip()}\n"
        f"Переплёт — {binding}\nСрок и пожелания — {wishes.strip() or 'не указаны'}"
    )
    try:
        sent = await send_to_topic(db, uid, "sendMessage", {"text": card}, user=auth["user"])
    except Exception:
        logging.exception("Print request delivery failed %s", number)
        await db.rollback()
        row = await db.get(PrintRequest, row_id)
        sent = False
    row.state = "sent" if sent else "failed"
    await db.commit()
    if not sent:
        raise HTTPException(
            503, "Менеджер пока не получил заявку. Повторите отправку или напишите в поддержку."
        )
    if manager_chat_id():
        send_manager_message_sync(
            text=f"🖨 Печать №{number}\n{card}",
            thread_id=ops_print_outbound_thread_id(),
        )
    try:
        pdf_data = await to_thread(download_bytes, order.print_key or order.pdf_key)
        pdf_sent = await send_file_to_topic(
            db,
            uid,
            method="sendDocument",
            field="document",
            filename=f"{book_title(order)}.pdf",
            content=pdf_data,
            mime="application/pdf",
            extra={"caption": f"Макет для печати №{number}"},
            user=auth["user"],
        )
        if not pdf_sent:
            logging.error("Print request PDF failed number=%s order=%s", number, oid)
    except Exception:
        logging.exception("Print request PDF failed number=%s order=%s", number, oid)
    return {"number": number}
