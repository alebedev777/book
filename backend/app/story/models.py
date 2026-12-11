import json
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from app.schemas import StoryBook


class _Situation(BaseModel):
    place: str
    thing: str
    thing_en: str
    other_name: str = ""
    other_who: str = ""
    other_thing_en: str = ""
    moves: list[str]
    speech: str
    child_line: str


class _SpinePage(BaseModel):
    page: int
    move: int
    action: str
    because: str
    prop_state: str
    names_on_page: list[str]
    speech: bool = False


class _Spine(BaseModel):
    title: str
    hero_name: str
    pause_page: int
    pages: list[_SpinePage]


class _ProsePage(BaseModel):
    page: int
    text: str


class _Prose(BaseModel):
    title: str
    hero_name: str
    pages: list[_ProsePage]


@dataclass
class GeneratedStory:
    book: StoryBook
    situation: dict
    spine: dict
    review: dict


def _dump(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _parse(model: type[BaseModel], data: dict, name: str) -> BaseModel:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise RuntimeError(f"{name}_schema: {exc}") from exc
