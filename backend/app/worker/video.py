import asyncio
import logging
import uuid

import httpx
from botocore.exceptions import ClientError
from redis import Redis

from app.book_video import render_video, synthesize
from app.bot_notify import api_call, delete_message, deliver_file, send_text_sync
from app.config import get_settings
from app.db import SyncSession
from app.models import Order, OrderStatus
from app.schemas import StoryPage
from app.storage import download_bytes, upload_bytes

logger = logging.getLogger(__name__)


def _cached(key: str) -> bytes | None:
    try:
        return download_bytes(key)
    except ClientError as error:
        if error.response["Error"]["Code"] in {"404", "NoSuchKey", "NotFound"}:
            return None
        raise


def video_for_book(order_id: uuid.UUID, pages: list[StoryPage]) -> bytes:
    prefix = f"orders/{order_id}"
    folder = f"{prefix}/video/{get_settings().book_video_voice}"
    key = f"{folder}/book-highlight-v2.mp4"
    video = _cached(key)
    if video:
        return video

    def illustration(number: int) -> bytes:
        return download_bytes(f"{prefix}/pages/{number:02d}.jpg")

    with httpx.Client(timeout=90) as client:
        def narration(page: StoryPage) -> bytes:
            audio_key = f"{folder}/{page.page:02d}.pcm"
            audio = _cached(audio_key)
            if not audio:
                audio = synthesize(client, page.text)
                upload_bytes(audio, audio_key, "application/octet-stream")
            return audio

        video = render_video(pages, illustration, narration)
    upload_bytes(video, key, "video/mp4")
    return video


async def _show_video_activity(user_id: int) -> None:
    # Telegram clears the native animation after at most five seconds.
    while True:
        response = await api_call("sendChatAction", {"chat_id": user_id, "action": "upload_video"}, timeout=3)
        if not response.get("ok"):
            return
        await asyncio.sleep(4)


async def _send_video(oid: uuid.UUID, user_id: int, title: str, pages: list[StoryPage]) -> None:
    async with asyncio.TaskGroup() as group:
        activity = group.create_task(_show_video_activity(user_id))
        try:
            video = await asyncio.to_thread(video_for_book, oid, pages)
            result = await deliver_file(
                "sendVideo", chat_id=user_id, field="video", filename="book.mp4",
                content=video, mime="video/mp4",
                extra={"caption": f"«{title}»"[:1024], "supports_streaming": "true"},
            )
            if not result.ok:
                raise RuntimeError("Telegram video delivery failed")
        finally:
            activity.cancel()


def deliver_video(order_id: str, user_id: int, status_id: int | None = None) -> None:
    settings = get_settings()
    oid = uuid.UUID(order_id)
    with Redis.from_url(settings.celery_broker_url) as redis:
        lock = redis.lock(f"book-video:{oid}", timeout=1800, blocking=False)
        if not lock.acquire():
            return
        try:
            with SyncSession() as session:
                order = session.get(Order, oid)
                if not order or order.telegram_user_id != user_id or order.status != OrderStatus.done:
                    return
                if not settings.book_video_enabled or not settings.narration_key:
                    raise RuntimeError("Book video disabled")
                story = order.story_json or {}
                title = story.get("title") or "Сказка"
                pages = [StoryPage.model_validate(page) for page in story["pages"]]
            asyncio.run(_send_video(oid, user_id, title, pages))
        except Exception:
            logger.exception("Book video failed order=%s", oid)
            send_text_sync(
                telegram_user_id=user_id,
                text="Не удалось прислать видео. Попробуйте ещё раз, нажав кнопку под PDF.",
            )
        finally:
            lock.release()
            redis.delete(f"book-video:{oid}:requested")
            if status_id:
                asyncio.run(delete_message(user_id, status_id))
