import uuid

from fastapi import APIRouter, Depends, Form, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.characters_service import get_character_for_user
from app.config import get_settings
from app.db import get_db
from app.orders_service import create_order, get_order_for_user, order_to_out
from app.schemas import OrderCreateResponse, OrderOut
from app.storage import download_bytes, new_order_prefix, upload_bytes
from app.telegram_auth import validate_init_data
from app.worker.tasks import generate_book_task

router = APIRouter(prefix="/api", tags=["orders"])


@router.post("/orders", response_model=OrderCreateResponse)
async def post_order(
    init_data: str = Form(...),
    character_id: uuid.UUID = Form(...),
    style_id: str = Form(...),
    theme_id: str | None = Form(None),
    custom_theme: str | None = Form(None),
    door_id: str | None = Form(None),
    story_problem: str | None = Form(None),
    story_register: str | None = Form(None),
    story_who: str | None = Form(None),
    story_scene: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
) -> OrderCreateResponse:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    telegram_user_id = auth["telegram_user_id"]

    character = await get_character_for_user(db, character_id, telegram_user_id)
    if character is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Персонаж не найден.")

    order_id = uuid.uuid4()
    photo_key = f"{new_order_prefix(order_id)}/photo.jpg"
    upload_bytes(download_bytes(character.photo_key), photo_key, "image/jpeg")

    try:
        order = await create_order(
            db,
            order_id=order_id,
            telegram_user_id=telegram_user_id,
            character_id=character.id,
            theme_id=theme_id,
            custom_theme=custom_theme,
            door_id=door_id,
            style_id=style_id,
            child_name=character.name,
            child_age=character.age,
            photo_key=photo_key,
            story_problem=story_problem,
            story_register=story_register,
            story_who=story_who,
            story_scene=story_scene,
        )
    except ValueError as e:
        code = str(e)
        detail_map = {
            "rate_limit": "У вас уже есть книга в процессе создания.",
            "invalid_style": "Неизвестный стиль.",
            "invalid_theme": "Выберите ситуацию.",
            "invalid_class": "Выберите ситуацию.",
            "invalid_door": "Эта ситуация не из выбранной двери.",
            "invalid_who": "Укажите, о ком история.",
            "invalid_scene": "Выберите, как показать сцену.",
            "theme_conflict": "Своя тема больше не заменяет выбор двери.",
            "theme_required": "Выберите дверь и ситуацию.",
            "theme_rejected": "Тема не прошла проверку безопасности.",
            "no_credits": "На балансе нет книг. Оплатите пакет в боте.",
        }
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail_map.get(code, code),
        ) from e

    generate_book_task.delay(str(order.id))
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