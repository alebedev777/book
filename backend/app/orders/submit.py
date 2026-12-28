import logging
import uuid

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import AppError
from app.generation.llm.model_profile import models_for, use_models
from app.models import Character, Order, User
from app.orders.service import create_order
from app.storage import delete_object, new_order_prefix, upload_bytes
from app.commerce.store import refresh_free, singles
from app.worker.tasks import generate_book_task

ORDER_ERRORS = {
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


async def submit_order(
    db: AsyncSession,
    *,
    telegram_user_id: int,
    character_id: uuid.UUID,
    source: str,
    request_id: uuid.UUID,
    style_id: str,
    theme_id: str | None,
    custom_theme: str | None,
    door_id: str | None,
    story_problem: str | None,
    story_register: str | None,
    story_who: str | None,
    story_scene: str | None,
    voices: list[UploadFile] | None,
) -> Order:
    user = await db.get(User, telegram_user_id, with_for_update=True)
    if not user:
        raise AppError(404, "Откройте приложение заново.")
    request_key = f"{telegram_user_id}:{request_id}"
    existing = await db.scalar(select(Order).where(Order.request_key == request_key))
    if existing:
        return existing
    character = await db.get(Character, character_id, with_for_update=True)
    if not character or character.telegram_user_id != telegram_user_id:
        raise AppError(404, "Герой не найден.")
    if source == "free":
        await db.run_sync(refresh_free, user)
        if not user.gift_available:
            raise AppError(409, "Бесплатная мини-книга пока недоступна.")
    elif source == "single":
        if not any(p.details["heroes"] == [str(character_id)] for p, _ in await db.run_sync(singles, telegram_user_id)):
            raise AppError(409, "Купите большую книгу для этого героя.")
    elif user.books_balance < 1:
        raise AppError(409, "На балансе нет книг.")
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
    except Exception as exc:
        for key in voice_keys:
            delete_object(key)
        if not isinstance(exc, ValueError):
            raise
        code = str(exc)
        raise AppError(400, ORDER_ERRORS.get(code, code)) from exc

    try:
        generate_book_task.apply_async(args=[str(order.id)], retry=False)
    except Exception:
        logging.exception("Pending order will be dispatched by beat")
    return order
