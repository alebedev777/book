from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.commerce.account_service import referrals_out, save_suggestion
from app.auth import init_auth_form, init_auth_query
from app.support.threads import ThreadError, open_support
from app.db import get_db
from app.schemas import ReferralsOut

router = APIRouter(prefix="/api", tags=["account"])

_SUPPORT_UNAVAILABLE = "Поддержка сейчас недоступна. Попробуйте ещё раз."


@router.get("/referrals", response_model=ReferralsOut)
async def get_referrals(auth: dict = Depends(init_auth_query), db: AsyncSession = Depends(get_db)) -> ReferralsOut:
    return await referrals_out(db, auth["telegram_user_id"])


@router.post("/feedback")
async def post_feedback(
    text: str = Form(""),
    voice: UploadFile | None = File(None),
    auth: dict = Depends(init_auth_form),
    db: AsyncSession = Depends(get_db),
) -> dict:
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
async def post_support(
    auth: dict = Depends(init_auth_form),
    db: AsyncSession = Depends(get_db),
) -> dict:
    try:
        await open_support(db, auth["telegram_user_id"], auth["user"])
    except ThreadError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=_SUPPORT_UNAVAILABLE) from exc
    return {"ok": True}
