from app.llm_json import complete_json
from app.observability import observe
from app.schemas import StoryBook
from app.story.checks import _attach_pages, _code_notes, _normalize_review, _tokens
from app.story.models import (
    _Concepts,
    _Prose,
    _Selection,
    _Situation,
    _Spine,
    _Verdict,
    _dump,
    _parse,
)
from app.story.shape import _book_from_prose


@observe(name="concepts")
def _concepts(**variables: object) -> _Concepts:
    return _parse(
        _Concepts, complete_json("concepts", temperature=0.85, **variables), "concepts"
    )


@observe(name="concept_review")
def _choose(**variables: object) -> _Selection:
    return _parse(
        _Selection,
        complete_json("concept_review", temperature=0.25, **variables),
        "concept_review",
    )


@observe(name="situation")
def _situation(**variables: object) -> _Situation:
    return _parse(
        _Situation,
        complete_json("situation", temperature=0.65, **variables),
        "situation",
    )


@observe(name="spine")
def _spine(**variables: object) -> _Spine:
    return _parse(_Spine, complete_json("spine", temperature=0.4, **variables), "spine")


@observe(name="prose")
def _prose(**variables: object) -> _Prose:
    return _parse(_Prose, complete_json("prose", temperature=0.8, **variables), "prose")


@observe(name="rewrite")
def _rewrite(**variables: object) -> _Prose:
    return _parse(
        _Prose, complete_json("rewrite", temperature=0.6, **variables), "rewrite"
    )


@observe(name="review")
def _reviewed(
    prose: _Prose,
    situation: _Situation,
    spine: _Spine,
    *,
    page_count: int,
    max_words: int,
    parent_request: str,
    theme_id: str | None = None,
    **variables: object,
) -> tuple[dict, StoryBook]:
    book = _book_from_prose(prose, spine, situation)

    def review_text(feedback: str) -> dict:
        return _normalize_review(
            complete_json(
                "review",
                temperature=0.2,
                page_count=page_count,
                parent_request=parent_request,
                evidence_feedback=feedback,
                prose_json=_dump(prose.model_dump()),
                **variables,
            ),
            page_count,
        )

    model = review_text("")
    code_pages, whole_code = _code_notes(
        book, spine, max_words=max_words, theme_id=theme_id, parent_request=parent_request
    )

    def missing_evidence(verdict: dict) -> bool:
        if not parent_request or not verdict["criteria"]["brief_fidelity"]["ok"]:
            return False
        facts = verdict["facts"]
        return not facts or any(
            fact["source"] not in parent_request
            or fact["page"] > len(book.pages)
            or fact["quote"] not in book.pages[fact["page"] - 1].text
            for fact in facts
        )

    if model["ok"] and missing_evidence(model):
        model = review_text(
            "Исправь сверку: source копируй только из поля слов родителя, quote со страницы готового текста."
        )
    if missing_evidence(model):
        whole_code.append("Подтверди факты заказа точными цитатами заявки и страницы")
    review = _attach_pages(
        model,
        texts=[page.text for page in book.pages],
        code_pages=code_pages,
        whole_code=whole_code,
    )
    book.adult_note = review["adult_note"]
    words = _tokens(" ".join(page.text for page in book.pages))
    missing = [forms[0] for forms in situation.required_words
               if not any(form.casefold().replace("ё", "е") in words for form in forms)]
    if missing:
        review.update(ok=False, repair="plan" if review["repair"] == "plan" else "concept",
                      book=review["book"] + ". В тексте утрачены детали заявки: " + ", ".join(missing))
    if review["ok"] and parent_request:
        fidelity = _parse(
            _Verdict,
            complete_json(
                "brief_check",
                temperature=0,
                parent_request=parent_request,
                prose_json=_dump(prose.model_dump()),
            ),
            "brief_check",
        )
        review["brief_check"] = fidelity.model_dump()
        if not fidelity.ok:
            review.update(ok=False, repair="concept", book=fidelity.reason)
    return review, book
