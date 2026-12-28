import asyncio
import uuid

from app.telegram.notify import api_call, delete_message
from app.config import get_settings
from app.messaging.constants import PARSE_MODE, VIDEO_PREPARING


async def enqueue_video(order_id: uuid.UUID, user_id: int) -> bool:
    from redis.asyncio import Redis

    from app.worker.celery_app import celery_app

    async with Redis.from_url(get_settings().celery_broker_url, socket_timeout=3) as redis:
        key = f"book-video:{order_id}:requested"
        if not await redis.set(key, "1", nx=True, ex=1800):
            return False
        # Publish only after we have the message ID. A cached video can arrive immediately.
        status_id = None
        try:
            status = await api_call(
                "sendMessage",
                {
                    "chat_id": user_id,
                    "text": VIDEO_PREPARING,
                    "parse_mode": PARSE_MODE,
                    "disable_notification": True,
                },
                timeout=3,
            )
            if status.get("ok"):
                status_id = status["result"]["message_id"]
            await asyncio.to_thread(
                celery_app.send_task,
                "app.worker.tasks.send_video_task",
                args=[str(order_id), user_id, status_id],
                retry=False,
            )
        except Exception:
            await redis.delete(key)
            if status_id:
                await delete_message(user_id, status_id)
            raise
    return True
