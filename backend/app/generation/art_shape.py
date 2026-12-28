import re
from typing import Literal

from app.schemas import StoryBook

_MAX_IN_FRAME = 3
_MAX_OTHERS = 6
_CAMERA_FALLBACK = (
    "A viewpoint inside this moment's place, wide enough to read the action and the space around it. "
    "Not a medium close-up and not a portrait."
)


def _as_str_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return []


def _as_int_list(value: object) -> list[int]:
    if isinstance(value, list):
        raw = value
    elif isinstance(value, str):
        raw = re.findall(r"\d+", value)
    else:
        return []
    pages: list[int] = []
    for item in raw:
        try:
            pages.append(int(item))
        except (TypeError, ValueError):
            continue
    return pages


def _story_pages(book: StoryBook) -> dict:
    return {
        "title": book.title,
        "hero_name": book.hero_name,
        "pages": [{"page": page.page, "text": page.text} for page in book.pages],
    }


def _kind(value: str) -> Literal["child", "adult", "animal"]:
    key = value.strip().lower()
    if key in {"child", "kid", "boy", "girl"}:
        return "child"
    if key in {"animal", "pet", "creature"}:
        return "animal"
    return "adult"


def _slug(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    return cleaned or fallback


def _unique_id(raw: str, used: set[str], fallback: str) -> str:
    base = _slug(raw, fallback)
    if base == "hero":
        base = fallback
    candidate = base
    number = 2
    while candidate in used:
        candidate = f"{base}_{number}"
        number += 1
    used.add(candidate)
    return candidate


def _valid_pages(pages: list[int], page_count: int) -> list[int]:
    seen: list[int] = []
    for number in pages:
        if 1 <= number <= page_count and number not in seen:
            seen.append(number)
    return seen


def _frame(ids: list[str] | None, allowed: set[str]) -> list[str]:
    if ids is None:
        return ["hero"] if "hero" in allowed else []
    chosen: list[str] = []
    for raw in ids:
        item = raw.strip()
        if item in allowed and item not in chosen:
            chosen.append(item)
        if len(chosen) == _MAX_IN_FRAME:
            break
    if not chosen and ids and "hero" in allowed:
        return ["hero"]
    return chosen


def _camera(value: str) -> str:
    text = value.strip()
    return text or _CAMERA_FALLBACK

