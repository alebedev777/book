import json
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    Field,
    StrictBool,
    StrictInt,
    StringConstraints,
    ValidationError,
)

from app.schemas import StoryBook

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class _Concept(BaseModel):
    id: StrictInt
    premise: Text
    hero_want: Text
    obstacle: Text
    stakes: Text
    turn: Text
    ending: Text
    reader_hook: Text


class _Concepts(BaseModel):
    candidates: list[_Concept] = Field(min_length=3, max_length=3)


class _ConceptVerdict(BaseModel):
    id: StrictInt
    premise_ok: StrictBool
    ok: StrictBool
    reason: Text


class _Selection(BaseModel):
    selected_id: StrictInt | None
    candidates: list[_ConceptVerdict] = Field(min_length=3, max_length=3)


class _WorldItem(BaseModel):
    id: Text
    name: Text
    appearance: Text  # English visual identity, shared by every illustration.


class _Move(BaseModel):
    action: Text
    because: Text
    consequence: Text


class _Situation(BaseModel):
    hero_want: Text
    obstacle: Text
    stakes: Text
    turn: Text
    ending: Text
    characters: list[Text] = Field(default_factory=list)
    places: list[_WorldItem] = Field(min_length=1, max_length=4)
    props: list[_WorldItem] = Field(default_factory=list, max_length=6)
    moves: list[_Move] = Field(min_length=2)


class _SpinePage(BaseModel):
    page: int
    move: int
    action: Text
    because: Text
    change: Text
    illustration: Text
    location_id: Text
    prop_ids: list[str] = Field(default_factory=list)
    prop_state: str = ""
    names_on_page: list[str]
    speech: bool = False


class _Spine(BaseModel):
    title: Text
    hero_name: Text
    pause_page: int | None = None
    pages: list[_SpinePage]


class _ProsePage(BaseModel):
    page: int
    text: Text


class _Prose(BaseModel):
    title: Text
    hero_name: Text
    pages: list[_ProsePage]


class _Verdict(BaseModel):
    ok: StrictBool
    reason: Text


class _BriefVerdict(_Verdict):
    premise_ok: StrictBool
    repair: Literal["none", "prose", "plan", "concept"] = "none"
    pages: list[StrictInt] = Field(default_factory=list)


class _Corrections(BaseModel):
    pages: list[_ProsePage] = Field(min_length=1)


class _Criteria(BaseModel):
    interest: _Verdict
    agency: _Verdict
    causality: _Verdict
    ending: _Verdict
    non_didactic: _Verdict
    brief_fidelity: _Verdict
    visual_consistency: _Verdict


class _SceneVerdict(_Verdict):
    basis_page: StrictInt | None
    scene_page: StrictInt


class _SequenceCriteria(BaseModel):
    continuity: _Verdict
    pacing: _Verdict
    motivation: _SceneVerdict
    setup: _SceneVerdict
    emotional_payoff: _SceneVerdict


class _MeaningCriteria(BaseModel):
    meaning_in_action: _Verdict
    emotional_safety: _Verdict
    parent_value: _Verdict
    age_fit: _Verdict
    conversation_potential: _Verdict


class _ReviewPage(BaseModel):
    page: StrictInt
    ok: StrictBool
    problem: str = ""
    fix: str = ""
    replacement: str = ""


class _FactEvidence(BaseModel):
    source: Text
    page: StrictInt = Field(ge=1)
    quote: Text


class _Review(BaseModel):
    facts: list[_FactEvidence]
    premise_ok: StrictBool
    ok: StrictBool
    repair: Literal["none", "prose", "plan", "concept"]
    book: Text
    sequence_editor: _SequenceCriteria
    criteria: _Criteria
    child_editor: _Criteria
    meaning_editor: _MeaningCriteria
    pages: list[_ReviewPage]
    adult_note: str = ""


@dataclass
class GeneratedStory:
    book: StoryBook
    situation: dict
    spine: dict
    review: dict


class StoryQualityError(RuntimeError):
    def __init__(self, audit: dict):
        super().__init__("story_quality_failed")
        self.audit = audit


class StoryContractError(RuntimeError):
    """The model response cannot be used as the next editorial artifact."""


def _dump(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _parse(model: type[BaseModel], data: dict, name: str):
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise StoryContractError(f"{name}_schema: {exc}") from exc
