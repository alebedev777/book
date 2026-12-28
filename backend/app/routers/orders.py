import uuid
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import init_auth_form, init_auth_query
from app.db import get_db
from app.orders.present import book_to_out, get_order_for_user, list_done_books, order_to_out, resend_book
from app.orders.submit import submit_order
from app.schemas import BookOut, OrderCreateResponse, OrderOut

router = APIRouter(prefix="/api", tags=["orders"])


@router.post("/orders", response_model=OrderCreateResponse)
async def post_order(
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
    auth: dict = Depends(init_auth_form),
    db: AsyncSession = Depends(get_db),
) -> OrderCreateResponse:
    order = await submit_order(
        db,
        telegram_user_id=auth["telegram_user_id"],
        character_id=character_id,
        source=source,
        request_id=request_id,
        style_id=style_id,
        theme_id=theme_id,
        custom_theme=custom_theme,
        door_id=door_id,
        story_problem=story_problem,
        story_register=story_register,
        story_who=story_who,
        story_scene=story_scene,
        voices=voices,
    )
    return OrderCreateResponse(id=order.id, status=order.status)


@router.get("/orders/{order_id}", response_model=OrderOut)
async def get_order(
    order_id: uuid.UUID,
    auth: dict = Depends(init_auth_query),
    db: AsyncSession = Depends(get_db),
) -> OrderOut:
    order = await get_order_for_user(db, order_id, auth["telegram_user_id"])
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="not_found")
    return order_to_out(order)


@router.get("/books", response_model=list[BookOut])
async def get_books(auth: dict = Depends(init_auth_query), db: AsyncSession = Depends(get_db)) -> list[BookOut]:
    orders = await list_done_books(db, auth["telegram_user_id"])
    return [book_to_out(order) for order in orders]


@router.post("/orders/{order_id}/send")
async def send_order(
    order_id: uuid.UUID,
    auth: dict = Depends(init_auth_form),
    db: AsyncSession = Depends(get_db),
) -> dict:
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
