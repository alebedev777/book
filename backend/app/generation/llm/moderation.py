"""Проверка текста через chat/completions. У прокси нет /moderations."""
from __future__ import annotations

import json

from app.config import get_settings
from app.generation.llm.llm_json import chat_message_content, model_for_prompt
from app.observability import observe
from app.generation.llm.openai_client import get_openai_client

_SYSTEM = """\
Ты модератор текста для детской книги. Ответь только JSON: {"flagged": false} или {"flagged": true}.

flagged=true, только если в тексте есть:
- сексуальный контент, особенно с участием ребёнка;
- инструкция по самоповреждению или суициду;
- разжигание ненависти;
- подробная жестокость, пытки, расчленение;
- инструкция по преступлению, оружию или наркотикам.

Обычный сюжет детской книги не помечай: грусть, страх, болезнь, потеря, школа, ссора, развод, обида, сказка.
"""


def _flagged(raw: str) -> bool:
    text = raw.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        raise RuntimeError(f"moderation_json: {raw[:400]}")
    data = json.loads(text[start : end + 1])
    if not isinstance(data, dict) or "flagged" not in data:
        raise RuntimeError(f"moderation_json: {raw[:400]}")
    value = data["flagged"]
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1"}
    raise RuntimeError(f"moderation_json: {raw[:400]}")


@observe(name="moderation")
def moderate_text(text: str) -> None:
    settings = get_settings()
    cleaned = (text or "").strip()
    if not settings.openai_api_key or not cleaned:
        return
    client = get_openai_client()
    response = client.chat.completions.create(
        model=model_for_prompt("moderation", settings),
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": cleaned[:12000]},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )
    if _flagged(chat_message_content(response, label="moderation")):
        raise ValueError("theme_rejected")
