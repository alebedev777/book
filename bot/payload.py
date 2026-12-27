from aiogram.types import Message


def tg_user(user) -> dict:
    return {
        "id": user.id,
        "first_name": user.first_name or "",
        "last_name": user.last_name,
        "username": user.username,
        "language_code": getattr(user, "language_code", None),
    }


def api_message(message: Message) -> dict:
    data: dict = {
        "text": message.text,
        "caption": message.caption,
        "message_thread_id": message.message_thread_id,
    }
    user = message.from_user
    if user is not None:
        data["from"] = {
            "id": user.id,
            "is_bot": user.is_bot,
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
        }
    if message.document is not None:
        data["document"] = {"file_id": message.document.file_id}
    if message.photo:
        data["photo"] = [{"file_id": item.file_id} for item in message.photo]
    if message.video is not None:
        data["video"] = {"file_id": message.video.file_id}
    if message.audio is not None:
        data["audio"] = {"file_id": message.audio.file_id}
    if message.voice is not None:
        data["voice"] = {"file_id": message.voice.file_id}
    origin = message.forward_origin
    if origin is not None:
        origin_type = getattr(origin, "type", None)
        kind = getattr(origin_type, "value", origin_type)
        sender = getattr(origin, "sender_user", None)
        if kind == "user":
            data["forward_origin"] = {
                "type": "user",
                "sender_user": {"is_bot": bool(sender and sender.is_bot)},
            }
    forward_from = getattr(message, "forward_from", None)
    if forward_from is not None:
        data["forward_from"] = {"is_bot": forward_from.is_bot}
    return data


def start_code(message: Message) -> str | None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        return None
    payload = parts[1].strip()
    if not payload.startswith("ref_"):
        return None
    code = payload[4:].strip()
    if not code or len(code) > 16:
        return None
    return code
