from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.account_service import referrals_out, save_suggestion
from app.client_threads import ThreadError, open_support
from app.config import get_settings
from app.db import get_db
from app.schemas import ReferralsOut
from app.telegram_auth import validate_init_data

router = APIRouter(prefix="/api", tags=["account"])

_SUPPORT_UNAVAILABLE = "Поддержка сейчас недоступна. Попробуйте ещё раз."


class SupportIn(BaseModel):
    init_data: str


@router.get("/referrals", response_model=ReferralsOut)
async def get_referrals(init_data: str = Query(...), db: AsyncSession = Depends(get_db)) -> ReferralsOut:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    return await referrals_out(db, auth["telegram_user_id"])


@router.post("/feedback")
async def post_feedback(
    init_data: str = Form(...),
    text: str = Form(""),
    voice: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
) -> dict:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    voice_payload = None
    if voice and voice.filename:
        raw = await voice.read()
        if raw:
            voice_payload = (raw, voice.filename, voice.content_type or "application/octet-stream")
    try:
        await save_suggestion(db, auth["telegram_user_id"], text, voice=voice_payload)
    except ValueError as exc:
        code = str(exc)
        if code == "voice_too_large":
            detail = "Голосовое слишком длинное. Запишите короче."
        else:
            detail = "Напишите текст или запишите голосовое."
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    return {"ok": True}


@router.post("/support")
async def post_support(body: SupportIn, db: AsyncSession = Depends(get_db)) -> dict:
    settings = get_settings()
    auth = validate_init_data(body.init_data, settings.bot_token)
    try:
        await open_support(db, auth["telegram_user_id"], auth["user"])
    except ThreadError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=_SUPPORT_UNAVAILABLE) from exc
    return {"ok": True}
