import re

from app.llm_json import complete_json
from app.observability import observe
from app.schemas import StoryBook
from app.story.checks import _attach_pages, _code_notes, _normalize_review
from app.story.models import (
    StoryContractError,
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


def _verbatim_excerpt(text: str, excerpt: str) -> str | None:
    """Keep the original whitespace in the audit even if the reviewer flattened dialogue."""
    if excerpt in text:
        return excerpt
    pattern = r"\s+".join(map(re.escape, excerpt.split()))
    match = re.search(pattern, text)
    return match.group() if match else None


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

    code_pages, whole_code = _code_notes(
        book, spine, max_words=max_words, theme_id=theme_id, parent_request=parent_request
    )

    def missing_evidence(verdict: dict) -> bool:
        if not parent_request or not verdict["criteria"]["brief_fidelity"]["ok"]:
            return False
        facts = verdict["facts"]
        for fact in facts:
            if fact["page"] > len(book.pages):
                return True
            source = _verbatim_excerpt(parent_request, fact["source"])
            quote = _verbatim_excerpt(book.pages[fact["page"] - 1].text, fact["quote"])
            if not source or not quote:
                return True
            fact.update(source=source, quote=quote)
        return not facts

    # An incomplete review needs another reading, not another book.
    try:
        model = review_text("")
    except StoryContractError:
        model = review_text("Верни все блоки проверки и все страницы в заданной структуре JSON.")
    else:
        if model["ok"] and missing_evidence(model):
            model = review_text(
                "Исправь сверку: скопируй короткие непрерывные фрагменты, source из parent_request, "
                "quote из текста одной страницы. Не склеивай цитаты многоточием."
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
    if review["ok"]:
        fidelity = _parse(
            _Verdict,
            complete_json(
                "brief_check",
                temperature=0,
                narrative_block=variables["narrative_block"],
                client_block=variables["client_block"],
                prose_json=_dump(prose.model_dump()),
            ),
            "brief_check",
        )
        review["brief_check"] = fidelity.model_dump()
        if not fidelity.ok:
            review.update(ok=False, repair="concept", book=fidelity.reason)
    return review, book
