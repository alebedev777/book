from app.llm_json import complete_json
from app.observability import observe
from app.schemas import StoryBook
from app.story.checks import _attach_pages, _code_notes, _normalize_review
from app.story.models import _Prose, _Situation, _Spine, _dump, _parse
from app.story.shape import _book_from_prose, _prepare_spine


@observe(name="situation")
def _situation(**variables: object) -> _Situation:
    data = complete_json("situation", temperature=0.4, **variables)
    for key in ("other_name", "other_who", "other_thing_en", "speech", "child_line"):
        if data.get(key) is None:
            data[key] = ""
    moves = data.get("moves")
    if isinstance(moves, str):
        data["moves"] = [part.strip(" \n-•") for part in moves.split("\n") if part.strip(" \n-•")]
    return _parse(_Situation, data, "situation")  # type: ignore[return-value]


@observe(name="spine")
def _spine(**variables: object) -> _Spine:
    data = _prepare_spine(complete_json("spine", temperature=0.3, **variables))
    spine = _parse(_Spine, data, "spine")
    return spine  # type: ignore[return-value]


@observe(name="prose")
def _prose(**variables: object) -> _Prose:
    data = complete_json("prose", temperature=0.75, **variables)
    return _parse(_Prose, data, "prose")  # type: ignore[return-value]


@observe(name="review")
def _review_model(**variables: object) -> dict:
    return complete_json("review", temperature=0.2, **variables)


@observe(name="rewrite")
def _rewrite(**variables: object) -> _Prose:
    data = complete_json("rewrite", temperature=0.45, **variables)
    return _parse(_Prose, data, "rewrite")  # type: ignore[return-value]


def _reviewed(
    prose: _Prose,
    situation: _Situation,
    spine: _Spine,
    *,
    page_count: int,
    age_hint: str,
    meaning_block: str,
    situation_json: str,
    spine_json: str,
    child_name: str,
) -> tuple[dict, StoryBook]:
    book = _book_from_prose(prose, "")
    model = _normalize_review(
        _review_model(
            page_count=page_count,
            age_hint=age_hint,
            meaning_block=meaning_block,
            situation_json=situation_json,
            spine_json=spine_json,
            prose_json=_dump(prose.model_dump()),
        ),
        page_count,
    )
    code_pages, whole_code = _code_notes(
        book,
        situation,
        spine,
        child_name=child_name,
    )
    review = _attach_pages(
        model,
        texts=[page.text for page in book.pages],
        code_pages=code_pages,
        whole_code=whole_code,
    )
    book.adult_note = review["adult_note"]
    return review, book
