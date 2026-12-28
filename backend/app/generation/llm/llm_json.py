"""Один JSON-вызов chat-промпта из Langfuse."""
from __future__ import annotations

import json
from typing import Any

from app.config import get_settings
from app.generation.llm.model_profile import active_profile
from app.generation.llm.openai_client import get_openai_client
from app.generation.llm.prompts import compile_chat


# Concept selection and the independent final reading also use the creative model.
FAST_PROMPTS = frozenset(
    {
        "situation",
        "spine",
        "review",
        "theme_chat",
        "moderation",
        "insights",
    }
)


def model_for_prompt(name: str, settings=None) -> str:
    """Resolve a model while preserving the old single-model configuration."""
    settings = settings or get_settings()
    if profile := active_profile.get():
        return profile["fast" if name in FAST_PROMPTS else "text"]
    creative = (settings.openai_creative_model or settings.openai_chat_model).strip()
    fast = (settings.openai_fast_model or "").strip()
    if name in FAST_PROMPTS and fast:
        return fast
    return creative


def _response_choices(response: object) -> list:
    if isinstance(response, dict):
        raw = response.get("choices")
        return raw if isinstance(raw, list) else []
    choices = getattr(response, "choices", None)
    return choices if choices else []


def _choice_message_content(choice: object) -> str:
    if isinstance(choice, dict):
        message = choice.get("message") or {}
    else:
        message = getattr(choice, "message", None)
    if message is None:
        return ""
    if isinstance(message, dict):
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content
        if isinstance(content, list):
            parts = []
            for part in content:
                if not isinstance(part, dict):
                    continue
                if part.get("type") == "text" and part.get("text"):
                    parts.append(str(part["text"]))
                elif part.get("text"):
                    parts.append(str(part["text"]))
            joined = "".join(parts)
            if joined.strip():
                return joined
    else:
        content = getattr(message, "content", None)
        if isinstance(content, str) and content.strip():
            return content
    return ""


def chat_message_content(response, *, label: str = "chat") -> str:
    """Текст ответа chat-completions; router/прокси иногда отдаёт choices=null."""
    choices = _response_choices(response)
    if not choices:
        raise RuntimeError(f"{label}_empty_choices")
    text = _choice_message_content(choices[0]).strip()
    if not text:
        raise RuntimeError(f"{label}_empty_message")
    return text


def complete_json(name: str, *, temperature: float, **variables: object) -> dict[str, Any]:
    settings = get_settings()
    messages, langfuse_prompt = compile_chat(name, **variables)
    client = get_openai_client()
    if name != "theme_chat":
        client = client.with_options(max_retries=0)
    request: dict = {
        "model": model_for_prompt(name, settings),
        "messages": messages,
        "response_format": {"type": "json_object"},
        "temperature": temperature,
    }
    if langfuse_prompt is not None:
        request["langfuse_prompt"] = langfuse_prompt
    response = client.chat.completions.create(**request)
    raw = chat_message_content(response, label=name) or "{}"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{name}_json: {exc}; {raw[:400]}") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"{name}_json: ожидался объект")
    return data
