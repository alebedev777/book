from fastapi import APIRouter, Depends, Form, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.account_service import referrals_out, save_suggestion
from app.config import get_settings
from app.db import get_db
from app.schemas import ReferralsOut
from app.telegram_auth import validate_init_data

router = APIRouter(prefix="/api", tags=["account"])


@router.get("/referrals", response_model=ReferralsOut)
async def get_referrals(init_data: str = Query(...), db: AsyncSession = Depends(get_db)) -> ReferralsOut:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    return await referrals_out(db, auth["telegram_user_id"])


@router.post("/feedback")
async def post_feedback(
    init_data: str = Form(...),
    text: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    settings = get_settings()
    auth = validate_init_data(init_data, settings.bot_token)
    try:
        await save_suggestion(db, auth["telegram_user_id"], text)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Напишите предложение.") from exc
    return {"ok": True}
