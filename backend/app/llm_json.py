"""Один JSON-вызов chat-промпта из Langfuse."""
from __future__ import annotations

import json
from typing import Any

from app.config import get_settings
from app.openai_client import get_openai_client
from app.prompts import compile_chat


def complete_json(name: str, *, temperature: float, **variables: object) -> dict[str, Any]:
    settings = get_settings()
    messages, langfuse_prompt = compile_chat(name, **variables)
    client = get_openai_client()
    request: dict = {
        "model": settings.openai_chat_model,
        "messages": messages,
        "response_format": {"type": "json_object"},
        "temperature": temperature,
    }
    if langfuse_prompt is not None:
        request["langfuse_prompt"] = langfuse_prompt
    response = client.chat.completions.create(**request)
    raw = response.choices[0].message.content or "{}"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{name}_json: {exc}; {raw[:400]}") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"{name}_json: ожидался объект")
    return data
