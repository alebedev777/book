import uuid

from fastapi import APIRouter, Depends, Form, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing import BillingError, billing_message, confirm_stub_payment, create_pending_payment
from app.characters_service import upsert_user
from app.config import get_settings
from app.db import get_db
from app.schemas import PaymentOut
from app.telegram_auth import validate_init_data

router = APIRouter(prefix="/api", tags=["payments"])


def _payment_out(payment) -> PaymentOut:
    return PaymentOut(
        id=payment.id,
        pack_size=payment.pack_size,
        amount_minor=payment.amount_minor,
        currency=payment.currency,
        status=payment.status.value if hasattr(payment.status, "value") else str(payment.status),
        provider=payment.provider,
    )


@router.post("/payments", response_model=PaymentOut)
async def post_payment(
    init_data: str = Form(...),
    pack_size: int = Form(...),
    db: AsyncSession = Depends(get_db),
) -> PaymentOut:
    settings = get_settings()
    if not settings.payments_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=billing_message("payments_disabled"),
        )
    auth = validate_init_data(init_data, settings.bot_token)
    user = await upsert_user(db, auth["user"])
    try:
        payment = await create_pending_payment(db, user, pack_size)
    except BillingError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=billing_message(str(exc))) from exc
    return _payment_out(payment)


@router.post("/payments/{payment_id}/confirm", response_model=PaymentOut)
async def post_confirm_payment(
    payment_id: uuid.UUID,
    init_data: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> PaymentOut:
    settings = get_settings()
    if not settings.payments_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=billing_message("payments_disabled"),
        )
    if not settings.payments_stub:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=billing_message("stub_disabled"))
    auth = validate_init_data(init_data, settings.bot_token)
    try:
        payment, _, _ = await confirm_stub_payment(db, payment_id, auth["telegram_user_id"])
    except BillingError as exc:
        code = str(exc)
        status_code = status.HTTP_404_NOT_FOUND if code == "payment_not_found" else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=billing_message(code)) from exc
    return _payment_out(payment)
