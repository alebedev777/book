#!/usr/bin/env python3
"""Repeatable text-only evaluation. Calls the configured LLM; no images, database, or delivery."""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def generate_for_length(inputs, folder, row, generate):
    from app.story import StoryQualityError

    requested = inputs["page_count"]
    row["requested_pages"] = requested
    for length in (10, 8) if requested == 10 else (requested,):
        row["last_requested_pages"] = length
        try:
            result = generate(**{**inputs, "page_count": length}, verbose=True)
        except StoryQualityError as exc:
            write_json(folder / f"rejected-{length}.json", exc.audit)
            row.setdefault("rejections", []).append(
                {
                    "pages": length,
                    "attempts": [
                        attempt.get("contract_error")
                        or attempt.get("final", {}).get("book")
                        or attempt.get("selection", {})
                        for attempt in exc.audit.get("attempts", [])
                    ],
                }
            )
            if length != 10:
                raise
            print("Повтор на 8 страницах", flush=True)
        else:
            row["generated_pages"] = len(result.book.pages)
            return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file",
        type=Path,
        help="Optional credentials/config file; never copied to results",
    )
    parser.add_argument(
        "--case",
        action="append",
        dest="cases",
        help="Case id; repeat to select several",
    )
    parser.add_argument(
        "--compare-baseline",
        action="store_true",
        help="Also generate a one-call baseline",
    )
    parser.add_argument("--output", type=Path, help="New results directory")
    parser.add_argument("--cases-file", type=Path, default=BACKEND / "tests" / "story_cases.json")
    parser.add_argument(
        "--timeout", type=float, default=90, help="Timeout per model call, seconds"
    )
    args = parser.parse_args()
    if args.env_file:
        from dotenv import dotenv_values

        for key, value in dotenv_values(args.env_file).items():
            if value is not None:
                os.environ[key] = value
    # Evaluate these checked-out prompts, with no writes to the remote prompt registry or tracing.
    os.environ["LANGFUSE_PUBLIC_KEY"] = ""
    os.environ["LANGFUSE_SECRET_KEY"] = ""

    from app.catalog import class_fact_stands, format_class_brief
    from app.config import get_settings
    from app.llm_json import chat_message_content, model_for_prompt
    from app.openai_client import get_openai_client
    from app.prompts import GENERATION_PROMPT_REVISION
    from app.story import StoryQualityError, generate_story
    from app.story.brief import (
        _client_block,
        _purpose_block,
        _register_block,
        _word_budget,
    )
    from app.story.models import _Prose
    from app.story.shape import _require_pages
    import app.llm_json as llm_json

    settings = get_settings()
    if not settings.openai_api_key:
        parser.error("OPENAI_API_KEY is required for live evaluation")
    cases = json.loads(args.cases_file.read_text(encoding="utf-8"))
    known = {case["id"] for case in cases}
    if len(known) != len(cases) or any(
        not name or Path(name).name != name or name == ".." for name in known
    ):
        parser.error("Case ids must be unique directory names")
    if args.cases and not set(args.cases) <= known:
        parser.error(f"Unknown case; choose from {sorted(known)}")
    selected = [case for case in cases if not args.cases or case["id"] in args.cases]
    output = args.output or BACKEND.parent / "output" / (
        "story-eval-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    )
    output.mkdir(parents=True, exist_ok=False)
    client = get_openai_client().with_options(timeout=args.timeout, max_retries=0)
    llm_json.get_openai_client = lambda: client
    summary = {
        "models": {
            "creative": model_for_prompt("prose", settings),
            "fast": model_for_prompt("review", settings),
        },
        "prompt_source": "local",
        "prompt_version": GENERATION_PROMPT_REVISION,
        "cases": [],
        "human_evaluation": "pending",
    }
    failures = 0

    try:
        for case in selected:
            case_id = case["id"]
            folder = output / case_id
            folder.mkdir()
            inputs = {key: value for key, value in case.items() if key != "id"}
            write_json(folder / "input.json", inputs)
            row = {"id": case_id}
            summary["cases"].append(row)
            versions = []
            started = time.monotonic()
            print(f"[{case_id}] editorial pipeline", flush=True)
            try:
                result = generate_for_length(inputs, folder, row, generate_story)
                write_json(
                    folder / "generation.json",
                    {
                        "situation": result.situation,
                        "spine": result.spine,
                        "review": result.review,
                    },
                )
                write_json(folder / "story.json", result.book.model_dump())
                row["status"] = "accepted"
                row["attempts"] = len(result.review["attempts"])
                versions.append(
                    (
                        "editorial",
                        {
                            "title": result.book.title,
                            "pages": [
                                {"page": page.page, "text": page.text}
                                for page in result.book.pages
                            ],
                        },
                    )
                )
            except StoryQualityError as exc:
                write_json(folder / "generation.json", exc.audit)
                row["status"] = "rejected"
                failures += 1
            except Exception as exc:
                # Avoid writing credentials or raw provider responses into reports.
                row.update(
                    status="error",
                    error=type(exc).__name__,
                    status_code=getattr(exc, "status_code", None),
                )
                if isinstance(exc, (RuntimeError, ValueError)):
                    row["diagnostic"] = str(exc)
                failures += 1
                print(
                    f"[{case_id}] {row['error']} status={row['status_code']}",
                    flush=True,
                )
                if row.get("diagnostic"):
                    print(row["diagnostic"], flush=True)
            row["seconds"] = round(time.monotonic() - started, 2)

            if args.compare_baseline:
                print(f"[{case_id}] one-call baseline", flush=True)
                guidance, maximum = _word_budget(case["child_age"])
                brief = (
                    format_class_brief(
                        case["theme_id"],
                        who=case.get("who", ""),
                        scene=case.get("scene", ""),
                        child_age=case["child_age"],
                    )
                    if case["theme_id"]
                    else case["learning_goal"]
                )
                prompt = {
                    "request": _client_block(case["problem"]),
                    "theme": brief,
                    "purpose": _purpose_block(case["theme_id"]),
                    "register": _register_block(
                        case["register"], class_fact_stands(case["theme_id"])
                    ),
                    "child_name": case["child_name"],
                    "age": case["child_age"],
                    "page_count": row.get("generated_pages", case["page_count"]),
                    "length": guidance,
                    "max_words_per_page": maximum,
                }
                try:
                    response = client.chat.completions.create(
                        model=settings.openai_chat_model,
                        temperature=0.8,
                        response_format={"type": "json_object"},
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "Напиши интересную цельную детскую историю по запросу. Сохрани факты и возраст. "
                                    "Верни JSON: title, hero_name, pages — объекты с page и text. "
                                    "Ровно заданное число страниц с номерами от 1. Без пояснений и морали."
                                ),
                            },
                            {
                                "role": "user",
                                "content": json.dumps(prompt, ensure_ascii=False),
                            },
                        ],
                    )
                    baseline = _Prose.model_validate(
                        json.loads(chat_message_content(response))
                    )
                    _require_pages(baseline.pages, prompt["page_count"], "baseline")
                    write_json(folder / "baseline.json", baseline.model_dump())
                    versions.append(
                        (
                            "baseline",
                            {
                                "title": baseline.title,
                                "pages": [page.model_dump() for page in baseline.pages],
                            },
                        )
                    )
                    row["baseline_status"] = "generated_unreviewed"
                except Exception as exc:
                    row["baseline_status"] = type(exc).__name__
                    failures += 1
            if versions:
                random.SystemRandom().shuffle(versions)
                key = {}
                for label, (source, story) in zip(("A", "B"), versions):
                    write_json(folder / f"blind_{label}.json", story)
                    key[label] = source
                write_json(folder / "blind_key.json", key)
                write_json(
                    folder / "human_rating.json",
                    {
                        "preferred": None,
                        "scale": "1–5 для каждого текста; 5 — наивысшая оценка",
                        "ratings": {
                            label: dict.fromkeys(
                                (
                                    "interest",
                                    "naturalness",
                                    "non_didactic",
                                    "conversation",
                                    "reread",
                                )
                            )
                            for label in key
                        },
                        "comment": "",
                    },
                )
            write_json(output / "summary.json", summary)
    finally:
        client.close()
        write_json(output / "summary.json", summary)
    print(f"Results: {output}", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
