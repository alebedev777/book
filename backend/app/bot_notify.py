import io

import httpx

from app.config import get_settings


def webapp_keyboard(url: str) -> dict:
    return {"inline_keyboard": [[{"text": "Создать книгу", "web_app": {"url": url}}]]}


def pack_keyboard() -> dict:
    from app.billing import PACK_SIZES, pack_button_label

    row = [
        {"text": pack_button_label(size), "callback_data": f"buy:{size}"}
        for size in PACK_SIZES
    ]
    return {"inline_keyboard": [row]}


def _message_body(telegram_user_id: int, text: str, reply_markup: dict | None) -> dict:
    body: dict = {"chat_id": telegram_user_id, "text": text}
    if reply_markup:
        body["reply_markup"] = reply_markup
    return body


def send_text_sync(
    *,
    telegram_user_id: int,
    text: str,
    reply_markup: dict | None = None,
) -> None:
    settings = get_settings()
    if not settings.bot_token:
        raise RuntimeError("bot_token_missing")
    base = f"https://api.telegram.org/bot{settings.bot_token}"
    with httpx.Client(timeout=30) as client:
        response = client.post(f"{base}/sendMessage", json=_message_body(telegram_user_id, text, reply_markup))
        response.raise_for_status()


async def send_text(
    *,
    telegram_user_id: int,
    text: str,
    reply_markup: dict | None = None,
) -> None:
    settings = get_settings()
    if not settings.bot_token:
        return
    base = f"https://api.telegram.org/bot{settings.bot_token}"
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            f"{base}/sendMessage",
            json=_message_body(telegram_user_id, text, reply_markup),
        )
        response.raise_for_status()


async def send_book_to_user(
    *,
    telegram_user_id: int,
    pdf_bytes: bytes,
    title: str,
    preview_images: list[bytes],
) -> None:
    settings = get_settings()
    token = settings.bot_token
    base = f"https://api.telegram.org/bot{token}"

    async with httpx.AsyncClient(timeout=120) as client:
        await client.post(
            f"{base}/sendMessage",
            json={
                "chat_id": telegram_user_id,
                "text": f"Книга «{title}» готова!",
            },
        )
        files = {"document": (f"{title}.pdf", pdf_bytes, "application/pdf")}
        await client.post(
            f"{base}/sendDocument",
            data={"chat_id": str(telegram_user_id)},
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
            multipart.append(("media", (None, __import__("json").dumps(media))))
            for b in buffers:
                multipart.append(b)
            await client.post(f"{base}/sendMediaGroup", files=multipart)


def send_book_to_user_sync(
    *,
    telegram_user_id: int,
    pdf_bytes: bytes,
    title: str,
    preview_images: list[bytes],
) -> None:
    settings = get_settings()
    token = settings.bot_token
    base = f"https://api.telegram.org/bot{token}"

    with httpx.Client(timeout=120) as client:
        message = client.post(
            f"{base}/sendMessage",
            json={"chat_id": telegram_user_id, "text": f"Книга «{title}» готова!"},
        )
        message.raise_for_status()
        document = client.post(
            f"{base}/sendDocument",
            data={"chat_id": str(telegram_user_id)},
            files={"document": (f"{title}.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        )
        document.raise_for_status()