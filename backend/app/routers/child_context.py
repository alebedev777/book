import io
import uuid
from copy import deepcopy

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.characters_service import _forget, character_to_out, stop_unpublished
from app.child_context import ContextPatch, PersonInput
from app.config import get_settings
from app.db import get_db
from app.models import Character
from app.portraits import clear_portraits
from app.schemas import CharacterOut
from app.storage import upload_bytes
from app.telegram_auth import validate_init_data

router = APIRouter(prefix="/api/characters", tags=["child context"])
MAX_UPLOAD = 10 * 1024 * 1024


async def owned_character(
    db: AsyncSession, character_id: uuid.UUID, init_data: str
) -> Character:
    auth = validate_init_data(init_data, get_settings().bot_token)
    character = await db.scalar(
        select(Character)
        .where(
            Character.id == character_id,
            Character.telegram_user_id == auth["telegram_user_id"],
        )
        .options(selectinload(Character.looks))
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    if character is None:
        raise HTTPException(404, "Ребёнок не найден.")
    return character


def parse_payload(model, payload: str):
    try:
        return model.model_validate_json(payload)
    except ValidationError as exc:
        raise HTTPException(422, "Проверьте заполненные поля.") from exc


@router.patch("/{character_id}/context", response_model=CharacterOut)
async def patch_context(
    character_id: uuid.UUID,
    init_data: str = Form(...),
    payload: str = Form(..., max_length=20000),
    db: AsyncSession = Depends(get_db),
) -> CharacterOut:
    patch = parse_payload(ContextPatch, payload)
    character = await owned_character(db, character_id, init_data)
    context = deepcopy(character.context or {})
    changes = patch.model_dump(exclude_none=True, exclude_unset=True)
    if patch.profile is not None:
        changes["profile"] = {**context.get("profile", {}), **changes["profile"]}
    context.update(changes)
    character.context = context
    await db.commit()
    return character_to_out(character)


async def photo_bytes(photo: UploadFile) -> bytes:
    raw = await photo.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(400, "file_too_large")
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.width * source.height > 25_000_000:
                raise HTTPException(400, "file_too_large")
            source.thumbnail((1280, 1280))
            output = io.BytesIO()
            source.convert("RGB").save(output, format="JPEG", quality=85)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(400, "invalid_image_type") from exc


@router.put("/{character_id}/people/{person_id}", response_model=CharacterOut)
async def put_person(
    character_id: uuid.UUID,
    person_id: uuid.UUID,
    init_data: str = Form(...),
    payload: str = Form(..., max_length=5000),
    photo: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
) -> CharacterOut:
    data = parse_payload(PersonInput, payload)
    character = await owned_character(db, character_id, init_data)
    context = deepcopy(character.context or {})
    people = context.setdefault("people", [])
    old = next((person for person in people if person["id"] == str(person_id)), None)
    if old is None and len(people) >= 20:
        raise HTTPException(400, "Можно добавить до 20 близких.")
    old_key = old.get("photo_key") if old else None
    key = old_key
    uploaded = None
    # No consent means no upload and no retained photo, even for direct API callers.
    if not data.photo_consent or data.remove_photo:
        key = None
    elif photo is not None and photo.filename:
        raw = await photo_bytes(photo)
        key = f"characters/{character_id}/people/{person_id}/{uuid.uuid4()}.jpg"
        upload_bytes(raw, key, "image/jpeg")
        uploaded = key
    person = {
        **data.model_dump(exclude={"remove_photo", "photo_consent"}),
        "id": str(person_id),
        "photo_key": key,
    }
    context["people"] = [
        person if item["id"] == str(person_id) else item for item in people
    ]
    if old is None:
        context["people"].append(person)
    obsolete = []
    if key != old_key or not data.in_stories:
        obsolete = clear_portraits(character, str(person_id))
        if old is not None:
            await stop_unpublished(db, character, str(person_id))
    character.context = context
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        _forget(uploaded)
        raise
    for path in obsolete:
        _forget(path)
    if old_key and old_key != key:
        _forget(old_key)
    return character_to_out(character)


@router.delete("/{character_id}/people/{person_id}", response_model=CharacterOut)
async def delete_person(
    character_id: uuid.UUID,
    person_id: uuid.UUID,
    init_data: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> CharacterOut:
    character = await owned_character(db, character_id, init_data)
    context = deepcopy(character.context or {})
    people = context.get("people", [])
    removed = next(
        (person for person in people if person["id"] == str(person_id)), None
    )
    context["people"] = [person for person in people if person["id"] != str(person_id)]
    obsolete = clear_portraits(character, str(person_id))
    await stop_unpublished(db, character, str(person_id))
    character.context = context
    await db.commit()
    for path in obsolete:
        _forget(path)
    if removed:
        _forget(removed.get("photo_key"))
    return character_to_out(character)
