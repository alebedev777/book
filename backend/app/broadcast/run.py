from __future__ import annotations

import logging
import time
from collections import Counter
from typing import Any

from app.broadcast.audience import list_recipient_ids
from app.broadcast.media_transfer import transfer_content_media_to_client
from app.broadcast.payload import outbound_payload
from app.broadcast.rate_limit import SyncRateLimiter
from app.broadcast.telegram_sync import edit_message_sync, send_to_chat_sync
from app.config import get_settings

logger = logging.getLogger(__name__)

PROGRESS_EVERY = 75
PROGRESS_MIN_SECONDS = 2.5


def _progress_text(sent: int, total: int, ok: int, failed: int) -> str:
    return f"Рассылка… {sent} / {total}\nУспешно: {ok} · Ошибки: {failed}"


def _summary_text(
    *,
    ok: int,
    failed: int,
    blocked: int,
    total: int,
    errors: Counter[str],
) -> str:
    lines = [
        f"Готово.\nУспешно: {ok} · Ошибки: {failed} (заблокировали бота: {blocked}) · Всего: {total}",
    ]
    if errors:
        lines.append("")
        lines.append("Частые ошибки:")
        for desc, count in errors.most_common(5):
            short = desc if len(desc) <= 80 else desc[:77] + "…"
            lines.append(f"· {short} ({count})")
    return "\n".join(lines)


def run_client_broadcast(job: dict[str, Any]) -> dict[str, int]:
    settings = get_settings()
    limiter = SyncRateLimiter(settings.broadcast_rate_per_sec)

    chat_id = int(job["manager_chat_id"])
    thread_id = job.get("manager_thread_id")
    progress_message_id = int(job["progress_message_id"])
    manager_user_id = int(job["manager_user_id"])
    content: dict[str, Any] = transfer_content_media_to_client(
        job["content"],
        manager_chat_id=chat_id,
        manager_thread_id=thread_id,
    )

    try:
        method_payload = outbound_payload(content)
        if method_payload is None:
            edit_message_sync(
                chat_id=chat_id,
                message_id=progress_message_id,
                text="Рассылка отменена: пустой черновик.",
                thread_id=thread_id,
            )
            return {"ok": 0, "failed": 0, "total": 0}

        method, base_payload = method_payload
        recipients = list_recipient_ids()
        total = len(recipients)
        ok = 0
        failed = 0
        blocked = 0
        errors: Counter[str] = Counter()
        last_progress_at = 0.0

        edit_message_sync(
            chat_id=chat_id,
            message_id=progress_message_id,
            text=_progress_text(0, total, 0, 0),
            thread_id=thread_id,
        )

        for index, user_id in enumerate(recipients, start=1):
            payload = dict(base_payload)
            payload["chat_id"] = user_id
            outcome = send_to_chat_sync(method, payload, limiter=limiter)
            if outcome.ok:
                ok += 1
            else:
                failed += 1
                if outcome.blocked:
                    blocked += 1
                if outcome.error:
                    errors[outcome.error] += 1

            now = time.monotonic()
            if index % PROGRESS_EVERY == 0 or (now - last_progress_at) >= PROGRESS_MIN_SECONDS:
                edit_message_sync(
                    chat_id=chat_id,
                    message_id=progress_message_id,
                    text=_progress_text(index, total, ok, failed),
                    thread_id=thread_id,
                )
                last_progress_at = now

        edit_message_sync(
            chat_id=chat_id,
            message_id=progress_message_id,
            text=_summary_text(ok=ok, failed=failed, blocked=blocked, total=total, errors=errors),
            thread_id=thread_id,
        )
        return {"ok": ok, "failed": failed, "total": total}
    finally:
        _release_lock()
        from app.broadcast.draft import clear_draft

        clear_draft(manager_user_id)


def _release_lock() -> None:
    from app.broadcast.draft import release_active_lock

    release_active_lock()