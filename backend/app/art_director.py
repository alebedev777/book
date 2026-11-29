import json

from pydantic import BaseModel, ValidationError

from app.llm_json import complete_json
from app.observability import observe
from app.schemas import StoryBook


class _DesignPage(BaseModel):
    page: int
    camera: str
    scene: str
    prop_state: str


class _Design(BaseModel):
    palette: list[str]
    light_by_page: list[str]
    cover_scene: str
    pages: list[_DesignPage]


def _as_str_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return []


def _story_for_design(book: StoryBook) -> dict:
    return {
        "title": book.title,
        "hero_name": book.hero_name,
        "pages": [{"page": page.page, "text": page.text} for page in book.pages],
    }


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
    data = complete_json(
        "design",
        temperature=0.4,
        age=str(child_age if child_age else 5),
        style=style_prompt,
        page_count=len(book.pages),
        character_bible=character_bible or "a young child hero",
        situation_json=json.dumps(situation, ensure_ascii=False, indent=2),
        story_json=json.dumps(_story_for_design(book), ensure_ascii=False, indent=2),
    )
    data["palette"] = _as_str_list(data.get("palette"))
    data["light_by_page"] = _as_str_list(data.get("light_by_page"))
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
        page.illustration_scene = f"Camera: {directed.camera.strip()}. {directed.scene.strip()}"
        page.prop_state = directed.prop_state.strip()
        page.light = lights[page.page - 1]

    thing = str(situation.get("thing_en") or "").strip()
    other = str(situation.get("other_thing_en") or "").strip()
    book.props = "; ".join(part for part in (thing, other) if part) or "the objects named in the scene"
    book.palette = "; ".join(design.palette)
    book.cover_scene = design.cover_scene.strip()
    return design.model_dump()
