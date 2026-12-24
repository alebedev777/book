import uuid
from asyncio import to_thread
from copy import deepcopy
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing import reserve_order_book
from app.model_profile import models_for
from app.catalog import get_class, load_styles
from app.config import get_settings
from app.models import Character, Order, OrderStatus
from app.child_context import allowed_people
from app.storage import download_bytes, upload_bytes, delete_object
from app.moderation import moderate_text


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
    source: str | None = None,
    request_key: str | None = None,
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
        if (door_id or "").strip() != "own":
            raise ValueError("theme_conflict")
        return await _save_own_order(
            session,
            order_id=order_id, source=source, request_key=request_key,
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
    if not story_class.detail_optional and not _clip(story_problem, 2000):
        raise ValueError("story_required")
    if door.id != (door_id or "").strip():
        raise ValueError("invalid_door")

    who_ids = {option.id for option in story_class.who}
    who = _known_or_custom(story_who, who_ids, 160) if who_ids else None
    if who_ids and who is None:
        raise ValueError("invalid_who")

    scene = _known_or_custom(story_scene, {"literal", "image"}, 160) if story_class.ask_scene else None
    if story_class.focus_options and story_scene:
        if story_scene not in story_class.focus_options:
            raise ValueError("invalid_scene")
        scene = story_scene
    if story_class.ask_scene and scene is None:
        raise ValueError("invalid_scene")

    register = _register(story_register)
    if story_class.detail_optional and story_class.fact_stands:
        register = "life"

    order = _new_order(
        order_id=order_id, source=source, request_key=request_key,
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
        story_register=register,
        story_who=who,
        story_scene=scene,
        locale=locale,
    )
    return await _commit_order(session, order, telegram_user_id)


async def _save_own_order(
    session: AsyncSession,
    *,
    order_id: uuid.UUID,
    source: str | None = None,
    request_key: str | None = None,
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
        order_id=order_id, source=source, request_key=request_key,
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
    source: str | None = None,
    request_key: str | None = None,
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
        id=order_id, source=source, request_key=request_key,
        model_profile=models_for(source == "free") if source else None,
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
    await reserve_order_book(session, telegram_user_id, order)
    copied = []
    try:
        if order.character_id:
            character = await session.get(Character, order.character_id, with_for_update=True, populate_existing=True)
            if character is None or character.telegram_user_id != telegram_user_id:
                raise ValueError("character_missing")
            await to_thread(freeze_context, order, character, copied)
        await session.commit()
    except Exception:
        await session.rollback()
        for key in copied:
            try:
                await to_thread(delete_object, key)
            except Exception:
                pass
        raise
    await session.refresh(order)
    return order


def freeze_context(order, character, copied):
    """Snapshot only permitted references. Later edits cannot change a queued book."""
    snapshot = deepcopy(character.context or {})
    avoid = snapshot.get("profile", {}).get("avoid", [])
    selected = get_class(order.theme_id) if order.theme_id else None
    if selected and set(selected[1].conflicts).intersection(avoid):
        raise ValueError("excluded_theme")
    if order.is_gift:
        snapshot = {"profile": {"avoid": avoid}}
    snapshot["people"] = allowed_people(snapshot)

    def copy_ref(target, raw, key):
        portrait = (getattr(character, "portraits", None) or {}).get(f"{target}:{order.style_id}", {})
        approved = None if order.is_gift else portrait.get("selected")
        source = approved or raw
        upload_bytes(download_bytes(source), key, "image/jpeg")
        copied.append(key)
        return bool(approved)

    if order.source:
        snapshot["origin"] = character.photo_key
        snapshot["approved"] = copy_ref("hero", character.photo_key, order.photo_key)
    for person in snapshot["people"]:
        if person.get("photo_key"):
            key = f"orders/{order.id}/people/{person['id']}.jpg"
            person["origin"] = person["photo_key"]
            person["approved"] = copy_ref(person["id"], person["photo_key"], key)
            person["photo_key"] = key
    order.child_context = snapshot


def ensure_consent(session, order, *, final=False):
    """Stop unpublished work after someone leaves the cast or withdraws a photo."""
    context = order.child_context or {}
    if not context.get("origin"):
        return
    query = select(Character.photo_key, Character.context).where(
        Character.id == order.character_id, Character.telegram_user_id == order.telegram_user_id
    )
    row = session.execute(query.with_for_update() if final else query).first()
    if not row or row.photo_key != context["origin"]:
        raise ValueError("photo_changed")
    current = {p["id"]: p for p in allowed_people(row.context)}
    for person in context.get("people", []):
        live = current.get(person["id"])
        if not live or (person.get("origin") and person["origin"] != live.get("photo_key")):
            raise ValueError("person_changed")
