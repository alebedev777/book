from __future__ import annotations

from typing import Any


def _attach_entities(payload: dict[str, Any], *, entities: list | None, caption_entities: list | None) -> None:
    if entities:
        payload["entities"] = entities
    if caption_entities:
        payload["caption_entities"] = caption_entities


def outbound_payload(draft: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """Build Bot API method + payload for one recipient. No parse_mode."""
    media = draft.get("media")
    text = (draft.get("text") or "").strip()
    caption = draft.get("caption")
    if caption is None:
        caption = text if media else ""
    caption = (caption or "").strip()
    entities = draft.get("entities")
    caption_entities = draft.get("caption_entities")

    if media:
        kind = media.get("kind")
        file_id = media.get("file_id")
        if not kind or not file_id:
            return None
        if kind == "photo":
            payload: dict[str, Any] = {"photo": file_id}
            if caption:
                payload["caption"] = caption
            _attach_entities(payload, entities=None, caption_entities=caption_entities)
            return "sendPhoto", payload
        if kind == "video":
            payload = {"video": file_id}
            if caption:
                payload["caption"] = caption
            _attach_entities(payload, entities=None, caption_entities=caption_entities)
            return "sendVideo", payload
        if kind == "document":
            payload = {"document": file_id}
            if caption:
                payload["caption"] = caption
            _attach_entities(payload, entities=None, caption_entities=caption_entities)
            return "sendDocument", payload
        if kind == "audio":
            payload = {"audio": file_id}
            if caption:
                payload["caption"] = caption
            _attach_entities(payload, entities=None, caption_entities=caption_entities)
            return "sendAudio", payload
        if kind == "voice":
            return "sendVoice", {"voice": file_id}

    if not text:
        return None
    payload = {"text": text}
    _attach_entities(payload, entities=entities, caption_entities=None)
    return "sendMessage", payload


def draft_from_api_message(message: dict[str, Any]) -> dict[str, Any] | None:
    """Normalize serialized manager message into broadcast draft fields."""
    caption = message.get("caption") or ""
    text = message.get("text") or ""
    entities = message.get("entities")
    caption_entities = message.get("caption_entities")

    media: dict[str, str] | None = None
    if message.get("document"):
        media = {"kind": "document", "file_id": message["document"]["file_id"]}
    elif message.get("photo"):
        photos = message["photo"]
        media = {"kind": "photo", "file_id": photos[-1]["file_id"]}
    elif message.get("video"):
        media = {"kind": "video", "file_id": message["video"]["file_id"]}
    elif message.get("audio"):
        media = {"kind": "audio", "file_id": message["audio"]["file_id"]}
    elif message.get("voice"):
        media = {"kind": "voice", "file_id": message["voice"]["file_id"]}

    body_text = text or caption
    if not body_text and not media:
        return None

    draft: dict[str, Any] = {
        "text": text or caption,
        "caption": caption or text,
        "entities": entities,
        "caption_entities": caption_entities,
        "media": media,
    }
    return draft