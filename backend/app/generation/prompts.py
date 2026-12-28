"""Промпты генерации: Langfuse (label production), локальные файлы — fallback без ключей."""
from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from app.config import get_settings
from app.observability import configure_langfuse

CHAT_PROMPTS: dict[str, tuple[str, str]] = {
    "brief_check": ("brief_check_system.md", "brief_check_user.md"),
    "concepts": ("concepts_system.md", "concepts_user.md"),
    "concept_review": ("concept_review_system.md", "concept_review_user.md"),
    "situation": ("situation_system.md", "situation_user.md"),
    "spine": ("spine_system.md", "spine_user.md"),
    "prose": ("prose_system.md", "prose_user.md"),
    "revise": ("revise_system.md", "revise_user.md"),
    "review": ("review_system.md", "review_user.md"),
    "design": ("design_system.md", "design_user.md"),
    "cast": ("cast_system.md", "cast_user.md"),
    "theme_chat": ("theme_chat_system.md", "theme_chat_user.md"),
}

TEXT_PROMPTS: dict[str, str] = {
    "image_page": "image_page.md",
    "image_cover": "image_cover.md",
}

GENERATION_PROMPT_REVISION = "v13"
_prompt_usage: ContextVar[dict | None] = ContextVar("book_prompt_usage", default=None)


def remote_prompt_name(name: str) -> str:
    if name == "theme_chat":
        return "book/v2/theme_chat"
    if name == "design" or name in TEXT_PROMPTS:
        return f"book/v10/{name}"
    revision = "v6" if name == "cast" else GENERATION_PROMPT_REVISION
    return f"book/{revision}/{name}"


@contextmanager
def capture_prompts():
    usage: dict = {}
    token = _prompt_usage.set(usage)
    try:
        yield usage
    finally:
        _prompt_usage.reset(token)


def _record_prompt(name: str, fallback: Any, prompt: Any | None) -> None:
    usage = _prompt_usage.get()
    if usage is None:
        return
    template = getattr(prompt, "prompt", fallback) if prompt is not None else fallback
    digest = hashlib.sha256(json.dumps(template, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    usage[(name, digest)] = {
        "name": remote_prompt_name(name), "source": "langfuse" if prompt is not None else "local",
        "version": getattr(prompt, "version", None), "sha256": digest,
        "uses": usage.get((name, digest), {}).get("uses", 0) + 1,
    }


def _fill(template: str, **kwargs: object) -> str:
    out = template
    for key, value in kwargs.items():
        out = out.replace("{{" + key + "}}", "" if value is None else str(value))
    return out


def _prompt_dir():
    return get_settings().shared_dir / "prompts"


def _read(name: str) -> str:
    return (_prompt_dir() / name).read_text(encoding="utf-8")


def chat_fallback(name: str) -> list[dict[str, str]]:
    system_file, user_file = CHAT_PROMPTS[name]
    return [
        {"role": "system", "content": _read(system_file)},
        {"role": "user", "content": _read(user_file)},
    ]


def text_fallback(name: str) -> str:
    return _read(TEXT_PROMPTS[name])


def _variables(**kwargs: object) -> dict[str, str]:
    return {key: "" if value is None else str(value) for key, value in kwargs.items()}


def _langfuse_prompt(name: str, *, prompt_type: str, fallback: Any) -> Any | None:
    from langfuse import get_client

    prompt = get_client().get_prompt(
        remote_prompt_name(name),
        type=prompt_type,
        label="production",
        fallback=fallback,
    )
    if getattr(prompt, "is_fallback", False):
        return None
    return prompt


def compile_chat(name: str, **kwargs: object) -> tuple[list[dict[str, str]], Any | None]:
    """Сообщения chat-промпта и объект Langfuse для привязки к generation."""
    fallback = chat_fallback(name)
    variables = _variables(**kwargs)
    if not configure_langfuse():
        _record_prompt(name, fallback, None)
        return [_fill_message(message, variables) for message in fallback], None

    prompt = _langfuse_prompt(name, prompt_type="chat", fallback=fallback)
    _record_prompt(name, fallback, prompt)
    if prompt is None:
        return [_fill_message(message, variables) for message in fallback], None
    messages = [
        {"role": str(message["role"]), "content": str(message["content"])}
        for message in prompt.compile(**variables)
        if isinstance(message, dict) and message.get("role") and message.get("content") is not None
    ]
    return messages, prompt


def compile_text(name: str, **kwargs: object) -> str:
    fallback = text_fallback(name)
    variables = _variables(**kwargs)
    if not configure_langfuse():
        _record_prompt(name, fallback, None)
        return _fill(fallback, **variables)
    prompt = _langfuse_prompt(name, prompt_type="text", fallback=fallback)
    _record_prompt(name, fallback, prompt)
    if prompt is None:
        return _fill(fallback, **variables)
    return str(prompt.compile(**variables))


def _fill_message(message: dict[str, str], variables: dict[str, str]) -> dict[str, str]:
    return {"role": message["role"], "content": _fill(message["content"], **variables)}
