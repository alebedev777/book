import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.support.threads import deliver_suggestion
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
    return ReferralsOut(
        count=len(invited),
        bonus_books=get_settings().referral_bonus_books,
        invited=invited,
    )


VoicePayload = tuple[bytes, str, str]

_MAX_VOICE_BYTES = 5 * 1024 * 1024


async def save_suggestion(
    session: AsyncSession,
    telegram_user_id: int,
    text: str,
    *,
    voice: VoicePayload | None = None,
) -> None:
    cleaned = text.strip()
    has_voice = voice is not None and len(voice[0]) > 0
    if has_voice and len(voice[0]) > _MAX_VOICE_BYTES:
        raise ValueError("voice_too_large")
    if not has_voice and (len(cleaned) < 2 or len(cleaned) > 1000):
        raise ValueError("invalid_text")
    if has_voice and cleaned and len(cleaned) > 1000:
        raise ValueError("invalid_text")

    if has_voice and cleaned:
        stored = cleaned
    elif has_voice:
        stored = "[голосовое сообщение]"
    else:
        stored = cleaned

    user_row = await session.get(User, telegram_user_id)
    session.add(ClientMessage(id=uuid.uuid4(), telegram_user_id=telegram_user_id, text=stored))
    await session.commit()
    try:
        await deliver_suggestion(
            session,
            telegram_user_id,
            {
                "id": telegram_user_id,
                "username": user_row.username if user_row else None,
                "first_name": user_row.first_name if user_row else "",
                "last_name": user_row.last_name if user_row else None,
            },
            cleaned,
            voice if has_voice else None,
        )
    except Exception:
        logger.exception("suggestion forward failed user=%s", telegram_user_id)
