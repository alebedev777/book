import json
import re
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from app.llm_json import complete_json
from app.observability import observe
from app.schemas import CastMember, StoryBook

_MAX_IN_FRAME = 3
_MAX_OTHERS = 6
_CAMERA_FALLBACK = (
    "A viewpoint inside this moment's place, wide enough to read the action and the space around it. "
    "Not a medium close-up and not a portrait."
)


class _CastPerson(BaseModel):
    id: str = ""
    name: str = ""
    kind: str = "adult"
    who: str = ""
    look: str = ""
    on_stage: bool = True
    pages: list[int] = Field(default_factory=list)


class _CastList(BaseModel):
    people: list[_CastPerson] = Field(default_factory=list)


class _DesignPage(BaseModel):
    page: int
    camera: str = ""
    scene: str
    prop_state: str = ""
    in_frame: list[str] | None = None


class _Design(BaseModel):
    palette: list[str]
    light_by_page: list[str]
    cover_scene: str
    cover_camera: str = ""
    cover_in_frame: list[str] | None = None
    pages: list[_DesignPage]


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


@observe(name="cast")
def collect_cast(
    book: StoryBook,
    *,
    character_bible: str,
    child_age: int | None,
    situation: dict,
) -> list[CastMember]:
    """Читает готовую историю и записывает, кого можно нарисовать."""
    page_count = len(book.pages)
    data = complete_json(
        "cast",
        temperature=0.2,
        age=str(child_age if child_age else 5),
        page_count=page_count,
        hero_name=book.hero_name,
        character_bible=character_bible or "a young child hero",
        situation_json=json.dumps(situation, ensure_ascii=False, indent=2),
        story_json=json.dumps(_story_pages(book), ensure_ascii=False, indent=2),
    )
    people = data.get("people") or data.get("cast") or []
    if isinstance(people, list):
        for person in people:
            if isinstance(person, dict):
                person["pages"] = _as_int_list(person.get("pages"))
    try:
        parsed = _CastList.model_validate({"people": people if isinstance(people, list) else []})
    except ValidationError as exc:
        raise RuntimeError(f"cast_schema: {exc}") from exc

    hero_look = (character_bible or "a young child hero").strip()
    hero = CastMember(
        id="hero",
        name=book.hero_name or "the child",
        kind="child",
        who="the child the book is about",
        look=hero_look,
        on_stage=True,
        pages=[],
    )
    others: list[tuple[int, CastMember]] = []
    used = {"hero"}
    for index, person in enumerate(parsed.people):
        name = person.name.strip()
        if person.id.strip().lower() == "hero" or (name and name == book.hero_name):
            hero.pages = _valid_pages(person.pages, page_count)
            if person.who.strip():
                hero.who = person.who.strip()
            continue
        if not name:
            continue
        kind = _kind(person.kind)
        on_stage = bool(person.on_stage)
        pages = _valid_pages(person.pages, page_count) if on_stage else []
        look = person.look.strip()
        if not look:
            look = f"A {kind} with one stable face, hair, and outfit for the whole book."
        others.append(
            (
                index,
                CastMember(
                    id=_unique_id(person.id, used, f"person_{index + 1}"),
                    name=name,
                    kind=kind,
                    who=person.who.strip() or "a person in this story",
                    look=look,
                    on_stage=on_stage,
                    pages=pages,
                ),
            )
        )

    on_stage = [(index, item) for index, item in others if item.on_stage]
    off_stage = [(index, item) for index, item in others if not item.on_stage]
    on_stage.sort(key=lambda pair: (-len(pair[1].pages), pair[0]))
    book.cast = [hero, *[item for _, item in on_stage[:_MAX_OTHERS]], *[item for _, item in off_stage[:_MAX_OTHERS]]]
    return book.cast


@observe(name="art_direction")
def direct_book(
    book: StoryBook,
    *,
    character_bible: str,
    style_prompt: str,
    child_age: int | None,
    situation: dict,
) -> dict:
    """Пишет макет книги и заполняет кадры в StoryBook."""
    allowed = {member.id for member in book.cast if member.on_stage}
    cast_for_design = [
        {
            "id": member.id,
            "name": member.name,
            "kind": member.kind,
            "who": member.who,
            "on_stage": member.on_stage,
            "pages": member.pages,
        }
        for member in book.cast
    ]
    data = complete_json(
        "design",
        temperature=0.4,
        age=str(child_age if child_age else 5),
        style=style_prompt,
        page_count=len(book.pages),
        character_bible=character_bible or "a young child hero",
        cast_json=json.dumps(cast_for_design, ensure_ascii=False, indent=2),
        situation_json=json.dumps(situation, ensure_ascii=False, indent=2),
        story_json=json.dumps(_story_pages(book), ensure_ascii=False, indent=2),
    )
    data["palette"] = _as_str_list(data.get("palette"))
    data["light_by_page"] = _as_str_list(data.get("light_by_page"))
    if "cover_in_frame" in data:
        data["cover_in_frame"] = _as_str_list(data.get("cover_in_frame"))
    for page in data.get("pages") or []:
        if isinstance(page, dict) and "in_frame" in page:
            page["in_frame"] = _as_str_list(page.get("in_frame"))
    try:
        design = _Design.model_validate(data)
    except ValidationError as exc:
        raise RuntimeError(f"design_schema: {exc}") from exc

    numbers = [page.page for page in design.pages]
    expected = list(range(1, len(book.pages) + 1))
    if numbers != expected:
        raise RuntimeError(f"design: страницы {numbers}, нужно {expected}")

    lights = list(design.light_by_page)
    if len(lights) < len(book.pages):
        lights.extend([lights[-1] if lights else "soft daylight"] * (len(book.pages) - len(lights)))

    by_page = {page.page: page for page in design.pages}
    for page in book.pages:
        directed = by_page[page.page]
        page.camera = _camera(directed.camera)
        page.in_frame = _frame(directed.in_frame, allowed)
        page.illustration_scene = directed.scene.strip()
        page.prop_state = directed.prop_state.strip()
        page.light = lights[page.page - 1]

    thing = str(situation.get("thing_en") or "").strip()
    other = str(situation.get("other_thing_en") or "").strip()
    book.props = "; ".join(part for part in (thing, other) if part) or "the objects named in the scene"
    book.palette = "; ".join(design.palette)
    book.cover_scene = design.cover_scene.strip()
    book.cover_camera = _camera(design.cover_camera)
    book.cover_in_frame = _frame(design.cover_in_frame, allowed)
    return design.model_dump()
