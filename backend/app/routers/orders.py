import logging
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db
from app.models import Character, Order, User
from app.store import refresh_free, singles
from app.model_profile import models_for, use_models
from app.order_present import book_to_out, get_order_for_user, list_done_books, order_to_out, resend_book
from app.orders_service import create_order
from app.schemas import BookOut, OrderCreateResponse, OrderOut
from app.storage import delete_object, new_order_prefix, upload_bytes
from app.telegram_auth import validate_init_data
from app.worker.tasks import generate_book_task

router = APIRouter(prefix="/api", tags=["orders"])


@router.post("/orders", response_model=OrderCreateResponse)
async def post_order(
    init_data: str = Form(...),
    character_id: uuid.UUID = Form(...),
    source: Literal["single", "free", "balance"] = Form(...),
    request_id: uuid.UUID = Form(...),
    style_id: str = Form("watercolor"),
    theme_id: str | None = Form(None),
    custom_theme: str | None = Form(None),
    door_id: str | None = Form(None),
    story_problem: str | None = Form(None),
    story_register: str | None = Form(None),
    story_who: str | None = Form(None),
    story_scene: str | None = Form(None),
    voices: list[UploadFile] | None = File(None),
    db: AsyncSession = Depends(get_db),
) -> OrderCreateResponse:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    telegram_user_id = auth["telegram_user_id"]

    user = await db.get(User, telegram_user_id, with_for_update=True)
    if not user:
        raise HTTPException(404, "Откройте приложение заново.")
    request_key = f"{telegram_user_id}:{request_id}"
    existing = await db.scalar(select(Order).where(Order.request_key == request_key))
    if existing:
        return OrderCreateResponse(id=existing.id, status=existing.status)
    character = await db.get(Character, character_id, with_for_update=True)
    if not character or character.telegram_user_id != telegram_user_id:
        raise HTTPException(404, "Герой не найден.")
    if source == "free":
        await db.run_sync(refresh_free, user)
        if not user.gift_available:
            raise HTTPException(409, "Бесплатная мини-книга пока недоступна.")
        style_id, door_id, theme_id = "watercolor", "adventure", "treasure-hunt"
        story_problem = custom_theme = story_who = story_scene = voices = None
        story_register = "wonder"
    elif source == "single":
        if not any(p.details["heroes"] == [str(character_id)] for p in await db.run_sync(singles, telegram_user_id)):
            raise HTTPException(409, "Купите большую книгу для этого героя.")
    elif user.books_balance < 1:
        raise HTTPException(409, "На балансе нет книг.")
    locale = user.locale or "ru"

    order_id = uuid.uuid4()
    prefix = new_order_prefix(order_id)
    photo_key = f"{prefix}/photo.jpg"
    voice_keys: list[str] = []
    try:
        for index, voice in enumerate(voices or []):
            raw = await voice.read()
            if raw:
                key = f"{prefix}/voice-{index}.webm"
                upload_bytes(raw, key, voice.content_type or "application/octet-stream")
                voice_keys.append(key)
        with use_models(models_for(source == "free")):
            order = await create_order(
                db, order_id=order_id, source=source, request_key=request_key,
                telegram_user_id=telegram_user_id, character_id=character.id,
                theme_id=theme_id, custom_theme=custom_theme, door_id=door_id, style_id=style_id,
                child_name=character.name, child_age=character.age, photo_key=photo_key,
                story_problem=story_problem, theme_voice_keys=voice_keys or None,
                story_register=story_register, story_who=story_who, story_scene=story_scene, locale=locale,
            )
    except Exception as e:
        for key in voice_keys:
            delete_object(key)
        if not isinstance(e, ValueError):
            raise
        code = str(e)
        detail_map = {
            "rate_limit": "У вас уже есть книга в процессе создания.",
            "invalid_style": "Неизвестный стиль.",
            "excluded_theme": "Раньше вы попросили не включать эту тему в книги ребёнка. Выберите другую историю.",
            "invalid_theme": "Выберите ситуацию.",
            "invalid_class": "Выберите ситуацию.",
            "invalid_door": "Выберите ситуацию из этой темы.",
            "invalid_who": "Укажите, о ком история.",
            "invalid_scene": "Выберите, как показать сцену.",
            "theme_conflict": "Выберите готовую тему или опишите свою.",
            "theme_required": "Выберите тему и ситуацию.",
            "story_required": "Опишите один конкретный случай.",
            "theme_rejected": "Тема не прошла проверку безопасности.",
            "no_credits": "На балансе нет книг. Выберите большую книгу в приложении.",
        }
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail_map.get(code, code),
        ) from e

    try:
        generate_book_task.apply_async(args=[str(order.id)], retry=False)
    except Exception:
        logging.exception("Pending order will be dispatched by beat")
    return OrderCreateResponse(id=order.id, status=order.status)


@router.get("/orders/{order_id}", response_model=OrderOut)
async def get_order(
    order_id: uuid.UUID,
    init_data: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> OrderOut:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    order = await get_order_for_user(db, order_id, auth["telegram_user_id"])
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="not_found")
    return order_to_out(order)


@router.get("/books", response_model=list[BookOut])
async def get_books(init_data: str = Query(...), db: AsyncSession = Depends(get_db)) -> list[BookOut]:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    orders = await list_done_books(db, auth["telegram_user_id"])
    return [book_to_out(order) for order in orders]


@router.post("/orders/{order_id}/send")
async def send_order(
    order_id: uuid.UUID,
    init_data: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    order = await get_order_for_user(db, order_id, auth["telegram_user_id"])
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="not_found")
    try:
        await resend_book(order)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Книга ещё не готова.") from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Не удалось отправить книгу.") from exc
    return {"ok": True}
