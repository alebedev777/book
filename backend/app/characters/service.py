import uuid

from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.characters.context import context_to_out
from app.commerce.billing import allocate_referral_code, referral_link
from app.catalog import load_styles
from app.config import get_settings
from app.errors import AppError
from app.models import Character, Order, OrderStatus, User
from app.schemas import CharacterOut, LookOut, MeOut, UserOut
from app.commerce.store import refresh_free, active, singles
from app.characters.portraits import clear_portraits
from app.storage import delete_object, public_url, upload_bytes
from app.text import clip_text


def normalize_locale(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    primary = value.strip().lower().replace("_", "-").split("-", 1)[0]
    letters = "".join(ch for ch in primary if ch.isalpha())
    return letters[:8] or None


async def upsert_user(
    session: AsyncSession,
    telegram_user: dict,
    *,
    referral_code: str | None = None,
) -> User:
    telegram_user_id = int(telegram_user["id"])
    user = await session.get(User, telegram_user_id, with_for_update=True)
    first_name = clip_text(telegram_user.get("first_name"), 128) or ""
    last_name = clip_text(telegram_user.get("last_name"), 128)
    username = clip_text(telegram_user.get("username"), 64)
    photo_url = clip_text(telegram_user.get("photo_url"), 512)
    locale = normalize_locale(telegram_user.get("language_code") or telegram_user.get("languageCode"))
    if user is None:
        referred_by = await _referrer_id(session, referral_code, telegram_user_id)
        user = User(
            telegram_user_id=telegram_user_id,
            first_name=first_name,
            last_name=last_name,
            username=username,
            photo_url=photo_url,
            locale=locale or "ru",
            referral_code=await allocate_referral_code(session),
            referred_by_user_id=referred_by,
            gift_available=True,
        )
        session.add(user)
    else:
        await session.run_sync(refresh_free, user)
        user.first_name = first_name or user.first_name
        user.last_name = last_name
        user.username = username
        if photo_url:
            user.photo_url = photo_url
        if locale:
            user.locale = locale
        if not user.referral_code:
            user.referral_code = await allocate_referral_code(session)
    await session.commit()
    await session.refresh(user)
    return user


async def _referrer_id(session: AsyncSession, code: str | None, telegram_user_id: int) -> int | None:
    token = (code or "").strip()
    if not token:
        return None
    referrer_id = await session.scalar(select(User.telegram_user_id).where(User.referral_code == token))
    if referrer_id is None or referrer_id == telegram_user_id:
        return None
    return int(referrer_id)


async def list_characters(session: AsyncSession, telegram_user_id: int) -> list[Character]:
    result = await session.execute(
        select(Character)
        .where(Character.telegram_user_id == telegram_user_id)
        .options(selectinload(Character.looks))
        .order_by(Character.created_at)
    )
    return list(result.scalars().all())


async def get_character_for_user(
    session: AsyncSession, character_id: uuid.UUID, telegram_user_id: int
) -> Character | None:
    result = await session.execute(
        select(Character)
        .where(Character.id == character_id, Character.telegram_user_id == telegram_user_id)
        .with_for_update()
        .options(selectinload(Character.looks))
    )
    return result.scalar_one_or_none()


def forget_object(key: str | None) -> None:
    if not key:
        return
    try:
        delete_object(key)
    except Exception:
        return


async def owned_character(
    session: AsyncSession, character_id: uuid.UUID, telegram_user_id: int
) -> Character:
    character = await session.scalar(
        select(Character)
        .where(
            Character.id == character_id,
            Character.telegram_user_id == telegram_user_id,
        )
        .options(selectinload(Character.looks))
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    if character is None:
        raise AppError(404, "Ребёнок не найден.")
    return character


async def stop_unpublished(session, character, person_id=None):
    rows = await session.scalars(select(Order).where(
        Order.character_id == character.id, Order.status == OrderStatus.done,
        Order.deliver_at > func.now(),
    ).with_for_update())
    for order in rows:
        if person_id and not any(p["id"] == person_id for p in (order.child_context or {}).get("people", [])):
            continue
        order.status = OrderStatus.failed
        order.error_code = "consent_changed"
        order.error_message = "Состав семьи изменился. Повторите выпуск с новой анкетой."
        order.pdf_key = order.print_key = None
        order.preview_keys = None
        from app.reporting.events import record_order_event

        record_order_event(
            session,
            order,
            kind="error",
            status=OrderStatus.failed,
            error_code="consent_changed",
        )


def has_paid_book(db, character: Character) -> bool:
    uid = character.telegram_user_id
    return any(p.character_id == character.id for p in active(db, uid)) or any(
        p.details["heroes"] == [str(character.id)] for p, _ in singles(db, uid)
    )


def can_setup_family(db, character: Character) -> bool:
    return bool(character.family_setup_open) and has_paid_book(db, character)


def sync_family_setup(db, character: Character) -> None:
    character.family_setup_open = has_paid_book(db, character)


async def require_family_setup(session: AsyncSession, character: Character) -> None:
    if not await session.run_sync(can_setup_family, character):
        raise AppError(403, "Править героя и загружать близких можно перед купленной книгой или выпуском.")


async def update_character(
    session: AsyncSession,
    character_id: uuid.UUID,
    telegram_user_id: int,
    *,
    name: str,
    age: int | None,
    photo: bytes | None,
    photo_type: str,
) -> Character | None:
    character = await get_character_for_user(session, character_id, telegram_user_id)
    if character is None:
        return None
    await require_family_setup(session, character)
    character.name = name[:100]
    character.age = age
    obsolete = []
    if photo is not None:
        await stop_unpublished(session, character)
        obsolete = clear_portraits(character, "hero")
        obsolete.append(character.photo_key)
        character.photo_key = f"characters/{character.id}/{uuid.uuid4()}.jpg"
        for look in list(character.looks):
            obsolete.append(look.image_key)
            await session.delete(look)
        character.character_bible = None
        upload_bytes(photo, character.photo_key, photo_type)
    await session.commit()
    for key in obsolete:
        forget_object(key)
    return await get_character_for_user(session, character_id, telegram_user_id)


async def delete_character(session: AsyncSession, character_id: uuid.UUID, telegram_user_id: int) -> bool:
    await session.get(User, telegram_user_id, with_for_update=True)
    character = await get_character_for_user(session, character_id, telegram_user_id)
    if character is None:
        return False
    if await session.run_sync(has_paid_book, character):
        raise AppError(409, "У героя остались книги. Обратитесь в поддержку перед удалением.")
    await stop_unpublished(session, character)
    for key in clear_portraits(character):
        forget_object(key)
    await session.execute(update(Order).where(Order.character_id == character.id).values(character_id=None))
    for person in (character.context or {}).get("people", []):
        forget_object(person.get("photo_key"))
    for look in character.looks:
        forget_object(look.image_key)
    forget_object(character.photo_key)
    await session.delete(character)
    await session.commit()
    return True


def character_to_out(character: Character) -> CharacterOut:
    titles = {style.id: style.title_ru for style in load_styles()}
    ordered = sorted(character.looks, key=lambda look: look.updated_at, reverse=True)
    looks = [
        LookOut(
            style_id=look.style_id,
            title_ru=titles.get(look.style_id, look.style_id),
            status=look.status,
            image_url=public_url(look.image_key) if look.image_key else None,
            updated_at=look.updated_at,
        )
        for look in ordered
    ]
    for key, row in (getattr(character, "portraits", None) or {}).items():
        if key.startswith("hero:") and row.get("selected"):
            style = key.split(":", 1)[1]
            looks = [item for item in looks if item.style_id != style]
            looks.insert(0, LookOut(style_id=style, title_ru=titles.get(style, style),
                                    status="ready", image_url=public_url(row["selected"]),
                                    updated_at=character.updated_at))
    return CharacterOut(
        id=character.id,
        name=character.name,
        age=character.age,
        photo_url=public_url(character.photo_key),
        looks=looks,
        context=context_to_out(character.context),
        family_setup_open=bool(character.family_setup_open),
    )


def me_out(user: User, characters: list[Character]) -> MeOut:
    support = get_settings().support_username.strip().lstrip("@")
    return MeOut(
        user=UserOut(
            telegram_user_id=user.telegram_user_id,
            first_name=user.first_name,
            last_name=user.last_name,
            username=user.username,
            photo_url=user.photo_url,
        ),
        characters=[character_to_out(character) for character in characters],
        books_balance=user.books_balance,
        gift_available=user.gift_available,
        books_purchased=user.books_purchased,
        amount_paid_minor=user.amount_paid_minor,
        referral_code=user.referral_code,
        referral_link=referral_link(user.referral_code),
        payments_enabled=get_settings().payments_enabled,
        locale=user.locale or "ru",
        support_username=support or None,
    )
