import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Character, CharacterLook, LookStatus, Order
from app.storage import upload_bytes


def look_row(session: Session, character_id: uuid.UUID, style_id: str) -> CharacterLook | None:
    return session.scalar(
        select(CharacterLook).where(
            CharacterLook.character_id == character_id,
            CharacterLook.style_id == style_id,
        )
    )


def save_character_portrait(
    session: Session,
    order: Order,
    character_bible: str,
    hero_sheet: bytes | None,
) -> None:
    if order.character_id is None:
        return
    character = session.get(Character, order.character_id)
    if character is None:
        return
    if character_bible and not character.character_bible:
        character.character_bible = character_bible
    if hero_sheet:
        key = f"characters/{character.id}/looks/{order.style_id}.jpg"
        upload_bytes(hero_sheet, key, "image/jpeg")
        look = look_row(session, character.id, order.style_id)
        if look is None:
            look = CharacterLook(
                id=uuid.uuid4(),
                character_id=character.id,
                style_id=order.style_id,
                image_key=key,
                status=LookStatus.ready,
            )
            session.add(look)
        else:
            look.image_key = key
            look.status = LookStatus.ready
    session.commit()
