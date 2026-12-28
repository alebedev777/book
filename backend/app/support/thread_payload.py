def is_from_bot(message: dict) -> bool:
    if (message.get("from") or {}).get("is_bot"):
        return True
    origin = message.get("forward_origin") or {}
    if origin.get("type") == "user" and (origin.get("sender_user") or {}).get("is_bot"):
        return True
    if (message.get("forward_from") or {}).get("is_bot"):
        return True
    return False


def payload_from_message(message: dict) -> tuple[str, dict] | None:
    caption = message.get("caption") or ""
    if message.get("document"):
        payload: dict = {"document": message["document"]["file_id"]}
        if caption:
            payload["caption"] = caption
        return "sendDocument", payload
    photos = message.get("photo") or []
    if photos:
        payload = {"photo": photos[-1]["file_id"]}
        if caption:
            payload["caption"] = caption
        return "sendPhoto", payload
    if message.get("video"):
        payload = {"video": message["video"]["file_id"]}
        if caption:
            payload["caption"] = caption
        return "sendVideo", payload
    if message.get("audio"):
        payload = {"audio": message["audio"]["file_id"]}
        if caption:
            payload["caption"] = caption
        return "sendAudio", payload
    if message.get("voice"):
        return "sendVoice", {"voice": message["voice"]["file_id"]}
    text_value = message.get("text") or caption
    if not text_value:
        return None
    return "sendMessage", {"text": text_value}
