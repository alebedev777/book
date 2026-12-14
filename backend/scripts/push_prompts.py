#!/usr/bin/env python3
"""Публикует локальные промпты в Langfuse с меткой production."""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.observability import configure_langfuse  # noqa: E402
from app.prompts import CHAT_PROMPTS, TEXT_PROMPTS, chat_fallback, remote_prompt_name, text_fallback  # noqa: E402


def main() -> None:
    if not configure_langfuse():
        sys.exit("Нужны LANGFUSE_PUBLIC_KEY и LANGFUSE_SECRET_KEY")

    from langfuse import get_client

    client = get_client()
    for name in CHAT_PROMPTS:
        prompt = client.create_prompt(
            name=remote_prompt_name(name),
            type="chat",
            prompt=chat_fallback(name),
            labels=["production"],
            tags=["book", name],
            commit_message="Book v6: concept selection, causal plan, editorial quality gate",
        )
        print(f"{prompt.name} v{prompt.version} labels={prompt.labels}")

    for name in TEXT_PROMPTS:
        prompt = client.create_prompt(
            name=remote_prompt_name(name),
            type="text",
            prompt=text_fallback(name),
            labels=["production"],
            tags=["book", name],
            commit_message="Picture prompts without rendered story text",
        )
        print(f"{prompt.name} v{prompt.version} labels={prompt.labels}")


if __name__ == "__main__":
    main()
