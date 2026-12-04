import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot_notify import send_text
from app.config import get_settings
from app.models import ClientMessage, User
from app.schemas import InviteeOut, ReferralsOut

logger = logging.getLogger(__name__)


async def referrals_out(session: AsyncSession, telegram_user_id: int) -> ReferralsOut:
    result = await session.execute(
        select(User)
        .where(User.referred_by_user_id == telegram_user_id, User.books_purchased > 0)
        .order_by(User.created_at)
    )
    invited = [
        InviteeOut(
            first_name=user.first_name or "Без имени",
            username=user.username,
            photo_url=user.photo_url,
        )
        for user in result.scalars()
    ]
    return ReferralsOut(count=len(invited), invited=invited)


async def save_suggestion(session: AsyncSession, telegram_user_id: int, text: str) -> None:
    cleaned = text.strip()
    if len(cleaned) < 2 or len(cleaned) > 1000:
        raise ValueError("invalid_text")
    session.add(ClientMessage(id=uuid.uuid4(), telegram_user_id=telegram_user_id, text=cleaned))
    await session.commit()
    chat_id = get_settings().feedback_chat_id
    if not chat_id:
        return
    try:
        await send_text(
            telegram_user_id=chat_id,
            text=f"Предложение от {telegram_user_id}:\n{cleaned}",
        )
    except Exception:
        logger.exception("suggestion forward failed user=%s", telegram_user_id)
