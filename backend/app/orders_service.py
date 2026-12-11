import asyncio
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing import reserve_book
from app.bot_notify import send_book_to_user
from app.catalog import get_class, load_styles
from app.config import get_settings
from app.models import Order, OrderStatus
from app.moderation import moderate_text
from app.schemas import BookOut, OrderOut
from app.storage import download_bytes, public_url

logger = logging.getLogger(__name__)


async def count_active_orders(session: AsyncSession, telegram_user_id: int) -> int:
    active = (
        OrderStatus.pending,
        OrderStatus.generating_text,
        OrderStatus.generating_images,
        OrderStatus.building_pdf,
    )
    result = await session.execute(
        select(func.count())
        .select_from(Order)
        .where(
            and_(
                Order.telegram_user_id == telegram_user_id,
                Order.status.in_(active),
            )
        )
    )
    return int(result.scalar_one())


def _clip(value: str | None, limit: int) -> str | None:
    text = (value or "").strip()
    return text[:limit] if text else None


def _register(value: str | None) -> str:
    register = (value or "life").strip().lower()
    return register if register in ("life", "wonder") else "life"


def _words(value: str | None, limit: int) -> str | None:
    text = (value or "").strip()
    return text[:limit] if text else None


def _known_or_custom(value: str | None, known: set[str], limit: int) -> str | None:
    text = _words(value, limit)
    if text in known:
        return text
    if text and len(text) >= 2:
        moderate_text(text)
        return text
    return None


async def create_order(
    session: AsyncSession,
    *,
    order_id: uuid.UUID,
    telegram_user_id: int,
    theme_id: str | None,
    custom_theme: str | None,
    style_id: str,
    child_name: str,
    child_age: int | None,
    photo_key: str,
    character_id: uuid.UUID | None = None,
    door_id: str | None = None,
    story_problem: str | None = None,
    theme_voice_keys: list[str] | None = None,
    story_register: str | None = None,
    story_who: str | None = None,
    story_scene: str | None = None,
    locale: str = "ru",
) -> Order:
    settings = get_settings()

    if await count_active_orders(session, telegram_user_id) >= settings.rate_limit_active_orders:
        raise ValueError("rate_limit")

    style_ids = {s.id for s in load_styles()}
    if style_id not in style_ids:
        raise ValueError("invalid_style")

    spoken = _clip(story_problem, 4000) or _clip(custom_theme, 4000)
    if (custom_theme or "").strip():
        return await _save_own_order(
            session,
            order_id=order_id,
            telegram_user_id=telegram_user_id,
            character_id=character_id,
            style_id=style_id,
            child_name=child_name,
            child_age=child_age,
            photo_key=photo_key,
            spoken=spoken,
            theme_voice_keys=theme_voice_keys,
            story_register=story_register,
            locale=locale,
        )

    found = get_class(theme_id or "")
    if not found:
        raise ValueError("invalid_class")
    door, story_class = found
    if door.id != (door_id or "").strip():
        raise ValueError("invalid_door")

    who_ids = {option.id for option in story_class.who}
    who = _known_or_custom(story_who, who_ids, 160) if who_ids else None
    if who_ids and who is None:
        raise ValueError("invalid_who")

    scene = _known_or_custom(story_scene, {"literal", "image"}, 160) if story_class.ask_scene else None
    if story_class.ask_scene and scene is None:
        raise ValueError("invalid_scene")

    order = _new_order(
        order_id=order_id,
        telegram_user_id=telegram_user_id,
        character_id=character_id,
        theme_id=story_class.id,
        custom_theme=None,
        door_id=door.id,
        style_id=style_id,
        child_name=child_name,
        child_age=child_age,
        photo_key=photo_key,
        story_problem=_clip(story_problem, 2000),
        story_register=_register(story_register),
        story_who=who,
        story_scene=scene,
        locale=locale,
    )
    return await _commit_order(session, order, telegram_user_id)


async def _save_own_order(
    session: AsyncSession,
    *,
    order_id: uuid.UUID,
    telegram_user_id: int,
    character_id: uuid.UUID | None,
    style_id: str,
    child_name: str,
    child_age: int | None,
    photo_key: str,
    spoken: str | None,
    theme_voice_keys: list[str] | None,
    story_register: str | None,
    locale: str,
) -> Order:
    label = (spoken or "")[:500]
    if len(label) < 2:
        raise ValueError("invalid_theme")
    if get_settings().moderate_custom_themes:
        moderate_text(spoken or label)
    order = _new_order(
        order_id=order_id,
        telegram_user_id=telegram_user_id,
        character_id=character_id,
        theme_id=None,
        custom_theme=label,
        door_id="own",
        style_id=style_id,
        child_name=child_name,
        child_age=child_age,
        photo_key=photo_key,
        story_problem=spoken,
        theme_voice_keys=theme_voice_keys or None,
        story_register=_register(story_register),
        story_who=None,
        story_scene=None,
        locale=locale,
    )
    return await _commit_order(session, order, telegram_user_id)


def _new_order(
    *,
    order_id: uuid.UUID,
    telegram_user_id: int,
    character_id: uuid.UUID | None,
    theme_id: str | None,
    custom_theme: str | None,
    door_id: str,
    style_id: str,
    child_name: str,
    child_age: int | None,
    photo_key: str,
    story_problem: str | None,
    story_register: str,
    story_who: str | None,
    story_scene: str | None,
    locale: str,
    theme_voice_keys: list[str] | None = None,
) -> Order:
    settings = get_settings()
    return Order(
        id=order_id,
        telegram_user_id=telegram_user_id,
        character_id=character_id,
        theme_id=theme_id,
        custom_theme=custom_theme,
        door_id=door_id,
        style_id=style_id,
        child_name=child_name.strip()[:100],
        child_age=child_age,
        photo_key=photo_key,
        story_problem=story_problem,
        theme_voice_keys=theme_voice_keys,
        story_register=story_register,
        story_who=story_who,
        story_scene=story_scene,
        locale=(locale or "ru")[:8],
        prompt_version=settings.prompt_version,
        expires_at=datetime.now(UTC) + timedelta(days=settings.photo_ttl_days),
    )


async def _commit_order(session: AsyncSession, order: Order, telegram_user_id: int) -> Order:
    session.add(order)
    await session.flush()
    await reserve_book(session, telegram_user_id, order.id)
    await session.commit()
    await session.refresh(order)
    return order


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


async def resend_book(order: Order) -> None:
    if order.status != OrderStatus.done or not order.pdf_key:
        raise ValueError("not_ready")
    story = order.story_json if isinstance(order.story_json, dict) else {}
    title = book_title(order)
    adult_note = str(story.get("adult_note") or "")
    pdf_bytes = await asyncio.to_thread(download_bytes, order.pdf_key)
    previews: list[bytes] = []
    for key in list(order.preview_keys or [])[:4]:
        try:
            previews.append(await asyncio.to_thread(download_bytes, key))
        except Exception:
            logger.exception("preview download failed key=%s", key)
    await send_book_to_user(
        telegram_user_id=order.telegram_user_id,
        pdf_bytes=pdf_bytes,
        title=title,
        adult_note=adult_note,
        preview_images=previews,
    )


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