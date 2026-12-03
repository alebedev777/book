import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing import reserve_book
from app.catalog import get_class, load_styles
from app.config import get_settings
from app.models import Order, OrderStatus
from app.moderation import moderate_text
from app.schemas import OrderOut
from app.storage import public_url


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
    story_register: str | None = None,
    story_who: str | None = None,
    story_scene: str | None = None,
) -> Order:
    settings = get_settings()

    if await count_active_orders(session, telegram_user_id) >= settings.rate_limit_active_orders:
        raise ValueError("rate_limit")

    style_ids = {s.id for s in load_styles()}
    if style_id not in style_ids:
        raise ValueError("invalid_style")

    if custom_theme and custom_theme.strip():
        raise ValueError("theme_conflict")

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

    order = Order(
        id=order_id,
        telegram_user_id=telegram_user_id,
        character_id=character_id,
        theme_id=story_class.id,
        custom_theme=None,
        door_id=door.id,
        style_id=style_id,
        child_name=child_name.strip()[:100],
        child_age=child_age,
        photo_key=photo_key,
        story_problem=_clip(story_problem, 2000),
        story_register=_register(story_register),
        story_who=who,
        story_scene=scene,
        prompt_version=settings.prompt_version,
        expires_at=datetime.now(UTC) + timedelta(days=settings.photo_ttl_days),
    )
    session.add(order)
    await session.flush()
    await reserve_book(session, telegram_user_id, order_id)
    await session.commit()
    await session.refresh(order)
    return order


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