import io
import json
import logging
from dataclasses import dataclass

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


def webapp_keyboard(url: str) -> dict:
    return {"inline_keyboard": [[{"text": "Создать книгу", "web_app": {"url": url}}]]}


def pack_keyboard() -> dict:
    from app.billing import PACK_SIZES, pack_button_label

    row = [
        {"text": pack_button_label(size), "callback_data": f"buy:{size}"}
        for size in PACK_SIZES
    ]
    return {"inline_keyboard": [row]}


def book_delivery_caption(*, title: str, adult_note: str) -> str:
    lines = [f"«{title.strip()}»", "", "Для взрослого", ""]
    note = adult_note.strip()
    if note:
        lines.append(note)
    else:
        lines.append("—")
    caption = "\n".join(lines)
    if len(caption) > 1024:
        return caption[:1021] + "…"
    return caption


def _message_body(
    telegram_user_id: int,
    text: str,
    reply_markup: dict | None,
    parse_mode: str | None = None,
) -> dict:
    body: dict = {"chat_id": telegram_user_id, "text": text}
    if reply_markup:
        body["reply_markup"] = reply_markup
    if parse_mode:
        body["parse_mode"] = parse_mode
    return body


def send_text_sync(
    *,
    telegram_user_id: int,
    text: str,
    reply_markup: dict | None = None,
    parse_mode: str | None = None,
) -> None:
    settings = get_settings()
    if not settings.bot_token:
        raise RuntimeError("bot_token_missing")
    base = f"https://api.telegram.org/bot{settings.bot_token}"
    with httpx.Client(timeout=30) as client:
        response = client.post(
            f"{base}/sendMessage",
            json=_message_body(telegram_user_id, text, reply_markup, parse_mode),
        )
        response.raise_for_status()


async def send_audio(
    *,
    telegram_user_id: int,
    audio_bytes: bytes,
    filename: str,
    mime: str,
    caption: str | None = None,
) -> None:
    settings = get_settings()
    if not settings.bot_token:
        return
    base = f"https://api.telegram.org/bot{settings.bot_token}"
    data: dict[str, str] = {"chat_id": str(telegram_user_id)}
    if caption:
        data["caption"] = caption
    files = {"audio": (filename, audio_bytes, mime or "application/octet-stream")}
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(f"{base}/sendAudio", data=data, files=files)
        response.raise_for_status()


async def send_text(
    *,
    telegram_user_id: int,
    text: str,
    reply_markup: dict | None = None,
    parse_mode: str | None = None,
) -> None:
    settings = get_settings()
    if not settings.bot_token:
        return
    base = f"https://api.telegram.org/bot{settings.bot_token}"
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            f"{base}/sendMessage",
            json=_message_body(telegram_user_id, text, reply_markup, parse_mode),
        )
        response.raise_for_status()


def _book_buttons(order_id: str | None, gift: bool = False) -> dict[str, str]:
    settings = get_settings()
    rows = []
    if order_id and settings.book_video_enabled and settings.narration_key:
        rows.append([{"text": "▶️ Видео с озвучкой", "callback_data": f"video:{order_id}"}])
    if gift:
        rows.append([{"text": "Создать полную книгу", "web_app": {"url": settings.mini_app_url}}])
    return {"reply_markup": json.dumps({"inline_keyboard": rows})} if rows else {}


async def send_book_to_user(
    *,
    telegram_user_id: int,
    pdf_bytes: bytes,
    title: str,
    adult_note: str = "",
    preview_images: list[bytes],
    order_id: str | None = None,
) -> None:
    settings = get_settings()
    token = settings.bot_token
    base = f"https://api.telegram.org/bot{token}"
    caption = book_delivery_caption(title=title, adult_note=adult_note)

    async with httpx.AsyncClient(timeout=120) as client:
        files = {"document": (f"{title}.pdf", pdf_bytes, "application/pdf")}
        await client.post(
            f"{base}/sendDocument",
            data={"chat_id": str(telegram_user_id), "caption": caption, **_book_buttons(order_id)},
            files=files,
        )
        if preview_images:
            media = []
            buffers = []
            for i, img in enumerate(preview_images[:4]):
                field = f"photo{i}"
                buffers.append((field, (f"page_{i}.jpg", img, "image/jpeg")))
                media.append({"type": "photo", "media": f"attach://{field}"})
            multipart: list[tuple[str, tuple]] = [("chat_id", (None, str(telegram_user_id)))]
            multipart.append(("media", (None, json.dumps(media))))
            for b in buffers:
                multipart.append(b)
            await client.post(f"{base}/sendMediaGroup", files=multipart)


def send_book_to_user_sync(
    *,
    telegram_user_id: int,
    pdf_bytes: bytes,
    title: str,
    adult_note: str = "",
    preview_images: list[bytes],
    order_id: str | None = None,
    gift: bool = False,
) -> None:
    settings = get_settings()
    token = settings.bot_token
    base = f"https://api.telegram.org/bot{token}"
    caption = book_delivery_caption(title=title, adult_note=adult_note)
    if gift:
        caption = ("Подарочная мини-книга готова! Хотите продолжить? "
                   "В полной книге можно глубже раскрыть выбранную тему.\n\n" + caption)[:1024]

    with httpx.Client(timeout=120) as client:
        data = {"chat_id": str(telegram_user_id), "caption": caption}
        data.update(_book_buttons(order_id, gift))
        document = client.post(
            f"{base}/sendDocument",
            data=data,
            files={"document": (f"{title}.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        )
        document.raise_for_status()


@dataclass
class DeliverResult:
    ok: bool
    thread_dead: bool = False
    message_id: int | None = None


def thread_missing(body: dict) -> bool:
    description = str(body.get("description") or "").lower()
    return "message thread not found" in description or "topic_id_invalid" in description


async def api_call(method: str, payload: dict, *, timeout: float = 30) -> dict:
    settings = get_settings()
    if not settings.bot_token:
        return {"ok": False, "description": "bot_token_missing"}
    url = f"https://api.telegram.org/bot{settings.bot_token}/{method}"
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, json=payload)
    except httpx.HTTPError:
        logger.error("telegram %s failed", method)
        return {"ok": False, "description": "network"}
    try:
        body = response.json()
    except Exception:
        return {"ok": False, "description": "bad telegram response"}
    if not isinstance(body, dict):
        return {"ok": False, "description": "bad telegram response"}
    return body


async def api_call_file(
    method: str,
    *,
    chat_id: int,
    field: str,
    filename: str,
    content: bytes,
    mime: str,
    extra: dict | None = None,
    thread_id: int | None = None,
) -> dict:
    settings = get_settings()
    if not settings.bot_token:
        return {"ok": False, "description": "bot_token_missing"}
    url = f"https://api.telegram.org/bot{settings.bot_token}/{method}"
    data: dict[str, str] = {"chat_id": str(chat_id)}
    if thread_id is not None:
        data["message_thread_id"] = str(thread_id)
    for key, value in (extra or {}).items():
        if value is None:
            continue
        data[key] = str(value)
    files = {field: (filename, content, mime or "application/octet-stream")}
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(url, data=data, files=files)
    except httpx.HTTPError:
        logger.error("telegram %s upload failed", method)
        return {"ok": False, "description": "network"}
    try:
        body = response.json()
    except Exception:
        return {"ok": False, "description": "bad telegram response"}
    if not isinstance(body, dict):
        return {"ok": False, "description": "bad telegram response"}
    return body


async def delete_message(chat_id: int, message_id: int) -> None:
    body = await api_call("deleteMessage", {"chat_id": chat_id, "message_id": message_id})
    if not body.get("ok"):
        logger.warning("delete message failed: %s", body.get("description"))


async def _interpret(body: dict, chat_id: int, thread_id: int | None) -> DeliverResult:
    if not body.get("ok"):
        return DeliverResult(ok=False, thread_dead=thread_missing(body))
    result = body.get("result") or {}
    message_id = result.get("message_id")
    if thread_id is not None:
        landed = result.get("message_thread_id")
        if landed is None or int(landed) != int(thread_id):
            if message_id:
                await delete_message(chat_id, int(message_id))
            return DeliverResult(ok=False, thread_dead=True)
    return DeliverResult(ok=True, message_id=int(message_id) if message_id else None)


async def deliver(
    method: str,
    chat_id: int,
    payload: dict,
    *,
    thread_id: int | None = None,
) -> DeliverResult:
    data = dict(payload)
    data["chat_id"] = chat_id
    if thread_id is not None:
        data["message_thread_id"] = thread_id
    body = await api_call(method, data)
    return await _interpret(body, chat_id, thread_id)


async def deliver_file(
    method: str,
    *,
    chat_id: int,
    field: str,
    filename: str,
    content: bytes,
    mime: str,
    extra: dict | None = None,
    thread_id: int | None = None,
) -> DeliverResult:
    body = await api_call_file(
        method,
        chat_id=chat_id,
        field=field,
        filename=filename,
        content=content,
        mime=mime,
        extra=extra,
        thread_id=thread_id,
    )
    return await _interpret(body, chat_id, thread_id)
