import json

from pydantic import BaseModel, Field, ValidationError

from app.generation.media.art_shape import (
    _MAX_OTHERS,
    _as_int_list,
    _as_str_list,
    _camera,
    _frame,
    _kind,
    _story_pages,
    _unique_id,
    _valid_pages,
)
from app.characters.context import allowed_people
from app.generation.llm.llm_json import complete_json
from app.observability import observe
from app.schemas import CastMember, StoryBook

class _CastPerson(BaseModel):
    id: str = ""
    source_person_id: str | None = None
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



@observe(name="cast")
def collect_cast(
    book: StoryBook,
    *,
    character_bible: str,
    child_age: int | None,
    situation: dict,
    child_context: dict | None = None,
) -> list[CastMember]:
    """Читает готовую историю и записывает, кого можно нарисовать."""
    page_count = len(book.pages)
    people_by_id = {person["id"]: person for person in allowed_people(child_context)}
    cast_context = [{key: value for key, value in person.items()
                     if key in {"id", "name", "role", "description"}}
                    for person in people_by_id.values()]
    data = complete_json(
        "cast",
        temperature=0.2,
        age=str(child_age if child_age else 5),
        page_count=page_count,
        hero_name=book.hero_name,
        character_bible=character_bible or "a young child hero",
        situation_json=json.dumps({**situation, "known_people": cast_context}, ensure_ascii=False, indent=2),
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
                    source_person_id=person.source_person_id if person.source_person_id in people_by_id else None,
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
    spine: dict,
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
        spine_json=json.dumps(spine, ensure_ascii=False, indent=2),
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
    for frame in [design.cover_in_frame, *[page.in_frame for page in design.pages]]:
        if frame is None or len(frame) > 3 or len(set(frame)) != len(frame) or not set(frame) <= allowed:
            raise RuntimeError("design: неверный состав кадра")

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

    book.props = "; ".join(item["appearance"] for item in situation.get("props", []))
    book.palette = "; ".join(design.palette)
    book.cover_scene = design.cover_scene.strip()
    book.cover_camera = _camera(design.cover_camera)
    book.cover_in_frame = _frame(design.cover_in_frame, allowed)
    return design.model_dump()
