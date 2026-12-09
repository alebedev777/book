import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot_notify import send_audio, send_text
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

    session.add(ClientMessage(id=uuid.uuid4(), telegram_user_id=telegram_user_id, text=stored))
    await session.commit()
    chat_id = get_settings().feedback_chat_id
    if not chat_id:
        return
    try:
        header = f"Предложение от {telegram_user_id}"
        if cleaned:
            await send_text(telegram_user_id=chat_id, text=f"{header}:\n{cleaned}")
        else:
            await send_text(telegram_user_id=chat_id, text=f"{header}: голосовое сообщение")
        if has_voice:
            audio_bytes, filename, mime = voice
            await send_audio(
                telegram_user_id=chat_id,
                audio_bytes=audio_bytes,
                filename=filename,
                mime=mime,
                caption=header if cleaned else None,
            )
    except Exception:
        logger.exception("suggestion forward failed user=%s", telegram_user_id)
