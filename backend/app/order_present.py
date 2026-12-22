import asyncio
import io
import logging
import uuid

from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot_notify import send_book_to_user_sync
from app.models import Order, OrderStatus
from app.schemas import BookOut, OrderOut
from app.storage import download_bytes, public_url

logger = logging.getLogger(__name__)


def book_title(order: Order) -> str:
    story = order.story_json if isinstance(order.story_json, dict) else {}
    title = str(story.get("title") or "").strip()
    return title or order.child_name or "Книга"


def book_to_out(order: Order) -> BookOut:
    cover_key = order.cover_key
    if not cover_key and order.preview_keys:
        first = order.preview_keys[0]
        if isinstance(first, str):
            cover_key = first
    return BookOut(
        id=order.id,
        title=book_title(order),
        cover_url=public_url(cover_key) if cover_key else None,
        created_at=order.created_at,
    )


async def list_done_books(session: AsyncSession, telegram_user_id: int) -> list[Order]:
    result = await session.execute(
        select(Order)
        .where(Order.telegram_user_id == telegram_user_id, Order.status == OrderStatus.done)
        .order_by(Order.created_at.desc())
    )
    return list(result.scalars().all())


def _book_thumbnail(order: Order) -> bytes | None:
    for key in [order.cover_key, *(order.preview_keys or [])[:4]]:
        if not key:
            continue
        try:
            with Image.open(io.BytesIO(download_bytes(key))) as image:
                image.thumbnail((320, 320), Image.Resampling.LANCZOS)
                output = io.BytesIO()
                image.convert("RGB").save(output, "JPEG", quality=85)
                if output.tell() < 200_000:
                    return output.getvalue()
        except Exception:
            logger.warning("Book thumbnail unavailable key=%s", key)
    return None


def send_order_book(order: Order) -> None:
    if order.status != OrderStatus.done or not order.pdf_key:
        raise ValueError("not_ready")
    story = order.story_json if isinstance(order.story_json, dict) else {}
    send_book_to_user_sync(
        telegram_user_id=order.telegram_user_id,
        pdf_bytes=download_bytes(order.pdf_key),
        title=book_title(order),
        adult_note=str(story.get("adult_note") or ""),
        thumbnail=_book_thumbnail(order),
        order_id=str(order.id) if story.get("pages") else None,
        gift=order.is_gift,
    )


async def resend_book(order: Order) -> None:
    await asyncio.to_thread(send_order_book, order)


async def get_order_for_user(session: AsyncSession, order_id: uuid.UUID, telegram_user_id: int) -> Order | None:
    result = await session.execute(
        select(Order).where(Order.id == order_id, Order.telegram_user_id == telegram_user_id)
    )
    return result.scalar_one_or_none()


def order_to_out(order: Order) -> OrderOut:
    previews = None
    if order.preview_keys:
        previews = [public_url(k) for k in order.preview_keys]
    pdf_url = public_url(order.pdf_key) if order.pdf_key else None
    error_message = order.error_message
    if order.status == OrderStatus.failed and not error_message:
        error_message = "Не удалось создать книгу. Попробуйте позже."
    return OrderOut(
        id=order.id,
        status=order.status,
        progress_percent=order.progress_percent,
        page_count=order.page_count,
        preview_urls=previews,
        pdf_url=pdf_url,
        error_message=error_message,
        created_at=order.created_at,
    )