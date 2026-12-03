import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.characters_service import (
    character_to_out,
    delete_character,
    get_character_for_user,
    list_characters,
    me_out,
    update_character,
    upsert_user,
)
from app.config import get_settings
from app.db import get_db
from app.models import Character
from app.schemas import CharacterOut, MeOut
from app.storage import upload_bytes
from app.telegram_auth import validate_init_data

router = APIRouter(prefix="/api", tags=["characters"])

ALLOWED_IMAGE = {"image/jpeg", "image/png", "image/webp"}
MAX_UPLOAD = 10 * 1024 * 1024


@router.get("/me", response_model=MeOut)
async def get_me(init_data: str = Query(...), db: AsyncSession = Depends(get_db)) -> MeOut:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    user = await upsert_user(db, auth["user"])
    characters = await list_characters(db, user.telegram_user_id)
    return me_out(user, characters)


@router.post("/characters", response_model=CharacterOut)
async def post_character(
    init_data: str = Form(...),
    child_name: str = Form(...),
    child_age: int | None = Form(None),
    consent: str = Form(...),
    photo: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> CharacterOut:
    if consent.lower() not in ("true", "1", "yes", "on"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="consent_required")

    name = child_name.strip()
    if len(name) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Укажите имя ребёнка.")
    if child_age is not None and not 1 <= child_age <= 12:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Возраст от 1 до 12.")

    if photo.content_type not in ALLOWED_IMAGE:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid_image_type")
    contents = await photo.read()
    if len(contents) > MAX_UPLOAD:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="file_too_large")

    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    user = await upsert_user(db, auth["user"])

    character_id = uuid.uuid4()
    photo_key = f"characters/{character_id}/photo.jpg"
    upload_bytes(contents, photo_key, photo.content_type or "image/jpeg")

    character = Character(
        id=character_id,
        telegram_user_id=user.telegram_user_id,
        name=name[:100],
        age=child_age,
        photo_key=photo_key,
    )
    db.add(character)
    await db.commit()
    saved = await get_character_for_user(db, character_id, user.telegram_user_id)
    if saved is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="character_missing")
    return character_to_out(saved)


def _age(raw: str | None) -> int | None:
    text = (raw or "").strip()
    if not text:
        return None
    try:
        age = int(text)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Возраст от 1 до 12.") from error
    if not 1 <= age <= 12:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Возраст от 1 до 12.")
    return age


@router.patch("/characters/{character_id}", response_model=CharacterOut)
async def patch_character(
    character_id: uuid.UUID,
    init_data: str = Form(...),
    child_name: str = Form(...),
    child_age: str | None = Form(None),
    photo: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
) -> CharacterOut:
    name = child_name.strip()
    if len(name) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Укажите имя ребёнка.")
    age = _age(child_age)

    photo_bytes: bytes | None = None
    photo_type = "image/jpeg"
    if photo is not None and photo.filename:
        if photo.content_type not in ALLOWED_IMAGE:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid_image_type")
        photo_bytes = await photo.read()
        if not photo_bytes:
            photo_bytes = None
        elif len(photo_bytes) > MAX_UPLOAD:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="file_too_large")
        else:
            photo_type = photo.content_type or "image/jpeg"

    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    saved = await update_character(
        db,
        character_id,
        auth["telegram_user_id"],
        name=name,
        age=age,
        photo=photo_bytes,
        photo_type=photo_type,
    )
    if saved is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ребёнок не найден.")
    return character_to_out(saved)


@router.delete("/characters/{character_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_character(
    character_id: uuid.UUID,
    init_data: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> None:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    removed = await delete_character(db, character_id, auth["telegram_user_id"])
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ребёнок не найден.")
