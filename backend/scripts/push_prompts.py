#!/usr/bin/env python3
"""Публикует локальные промпты в Langfuse с меткой production."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.observability import configure_langfuse  # noqa: E402
from app.generation.llm.prompts import CHAT_PROMPTS, TEXT_PROMPTS, chat_fallback, remote_prompt_name, text_fallback  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-story", action="store_true", help="Сверить текстовые production-промпты без записи")
    args = parser.parse_args()
    if not configure_langfuse():
        sys.exit("Нужны LANGFUSE_PUBLIC_KEY и LANGFUSE_SECRET_KEY")

    from langfuse import get_client

    client = get_client()
    if args.check_story:
        mismatches = []
        for name in CHAT_PROMPTS:
            if name in {"cast", "design", "theme_chat"}:
                continue
            remote = client.get_prompt(remote_prompt_name(name), type="chat", label="production")
            if remote.prompt != chat_fallback(name):
                mismatches.append(remote_prompt_name(name))
        if mismatches:
            sys.exit("Расхождение production: " + ", ".join(mismatches))
        print("Все текстовые промпты совпадают с production.")
        return
    for name in CHAT_PROMPTS:
        prompt = client.create_prompt(
            name=remote_prompt_name(name),
            type="chat",
            prompt=chat_fallback(name),
            labels=["production"],
            tags=["book", name],
            commit_message=f"Publish {remote_prompt_name(name)}",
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
