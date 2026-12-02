import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.catalog import load_styles
from app.models import Character, User
from app.schemas import CharacterOut, LookOut, MeOut, UserOut
from app.storage import public_url


def _clip(value: str | None, limit: int) -> str | None:
    text = (value or "").strip()
    return text[:limit] if text else None


async def upsert_user(session: AsyncSession, telegram_user: dict) -> User:
    telegram_user_id = int(telegram_user["id"])
    user = await session.get(User, telegram_user_id)
    first_name = _clip(telegram_user.get("first_name"), 128) or ""
    last_name = _clip(telegram_user.get("last_name"), 128)
    username = _clip(telegram_user.get("username"), 64)
    photo_url = _clip(telegram_user.get("photo_url"), 512)
    if user is None:
        user = User(
            telegram_user_id=telegram_user_id,
            first_name=first_name,
            last_name=last_name,
            username=username,
            photo_url=photo_url,
        )
        session.add(user)
    else:
        user.first_name = first_name or user.first_name
        user.last_name = last_name
        user.username = username
        if photo_url:
            user.photo_url = photo_url
    await session.commit()
    await session.refresh(user)
    return user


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
        .options(selectinload(Character.looks))
    )
    return result.scalar_one_or_none()


def character_to_out(character: Character) -> CharacterOut:
    titles = {style.id: style.title_ru for style in load_styles()}
    looks = [
        LookOut(
            style_id=look.style_id,
            title_ru=titles.get(look.style_id, look.style_id),
            status=look.status,
            image_url=public_url(look.image_key) if look.image_key else None,
        )
        for look in character.looks
    ]
    return CharacterOut(
        id=character.id,
        name=character.name,
        age=character.age,
        photo_url=public_url(character.photo_key),
        looks=looks,
    )


def me_out(user: User, characters: list[Character]) -> MeOut:
    return MeOut(
        user=UserOut(
            telegram_user_id=user.telegram_user_id,
            first_name=user.first_name,
            last_name=user.last_name,
            username=user.username,
            photo_url=user.photo_url,
        ),
        characters=[character_to_out(character) for character in characters],
    )
