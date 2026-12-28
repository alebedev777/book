import re

from app.generation.llm.llm_json import complete_json
from app.observability import observe
from app.schemas import StoryBook
from app.story.checks import _attach_pages, _code_notes, _normalize_review
from app.story.models import (
    StoryContractError,
    _BriefVerdict,
    _Concepts,
    _Corrections,
    _Prose,
    _Selection,
    _Situation,
    _Spine,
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


@observe(name="revise")
def _revise(prose: _Prose, targets: list[int], **variables: object) -> _Prose:
    response = complete_json(
        "revise", temperature=0.4, targets=targets,
        prose_json=_dump(prose.model_dump()), **variables,
    )
    edits = _parse(_Corrections, response, "revise").pages
    if sorted(edit.page for edit in edits) != targets:
        raise StoryContractError("revise: нужны только указанные страницы, по одной правке на каждую")
    updated = prose.model_copy(deep=True)
    for edit in edits:
        page = updated.pages[edit.page - 1]
        if page.text == edit.text:
            raise StoryContractError("revise: замечание оставлено без исправления")
        page.text = edit.text
    return updated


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
    changed_pages: list[int] | None = None,
    theme_id: str | None = None,
    **variables: object,
) -> tuple[dict, StoryBook]:
    def check_text():
        book = _book_from_prose(prose, spine, situation)
        notes, whole = _code_notes(
            book, spine, max_words=max_words, theme_id=theme_id, parent_request=parent_request
        )
        return book, notes, whole

    book, code_pages, whole_code = check_text()
    warnings = {n: notes for n, notes in enumerate(code_pages, 1) if notes}
    model = _normalize_review(
        complete_json(
            "review",
            temperature=0.2,
            page_count=page_count,
            parent_request=parent_request,
            max_words=max_words,
            page_warnings=_dump(warnings),
            book_warnings=_dump(whole_code),
            edit_scope=(
                f"После доработки проверь всю книгу. Допустима правка только внутри {changed_pages}."
                if changed_pages else ""
            ),
            prose_json=_dump(prose.model_dump()),
            **variables,
        ),
        page_count,
    )
    # Only a single local edit is allowed, inside the existing review response.
    edits = [page for page in model["pages"] if page["replacement"].strip()]
    if model["ok"] and changed_pages and any(e["page"] not in changed_pages for e in edits):
        raise StoryContractError("review: редактор изменил страницу вне задания")
    if model["ok"] and len(edits) == 1:
        edit = edits[0]
        page = prose.pages[edit["page"] - 1]
        edit["original"] = page.text
        page.text = edit["replacement"].strip()
        book, code_pages, whole_code = check_text()
    elif model["ok"] and len(edits) > 1:
        raise StoryContractError("review: редактор заменил несколько страниц")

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

    if missing_evidence(model):
        whole_code.append("Подтверди факты заказа точными цитатами заявки и страницы")
    review = _attach_pages(
        model,
        texts=[page.text for page in book.pages],
        code_pages=code_pages,
        whole_code=whole_code,
    )
    book.adult_note = review["adult_note"]
    return review, book


@observe(name="brief_check")
def _brief_check(prose: _Prose, review: dict, variables: dict, format_note: str) -> None:
    """The independent reader sees the request and actual pages, never the outline or verdict."""
    fidelity = _parse(
        _BriefVerdict,
        complete_json(
            "brief_check",
            temperature=0,
            narrative_block=variables["narrative_block"],
            client_block=variables["client_block"],
            age_hint=variables["age_hint"],
            register_block=variables["register_block"],
            prose_json=_dump(prose.model_dump()),
            format_note=format_note,
        ),
        "brief_check",
    )
    if not fidelity.premise_ok:
        fidelity.ok = False
        fidelity.repair = "concept"
    if fidelity.ok != (fidelity.repair == "none"):
        raise StoryContractError("brief_check: оценка и вид исправления противоречат друг другу")
    if fidelity.repair == "prose":
        if not fidelity.pages or not set(fidelity.pages) <= set(range(1, len(prose.pages) + 1)):
            raise StoryContractError("brief_check: укажи страницы для правки текста")
        for number in fidelity.pages:
            review["pages"][number - 1].update(ok=False, problem=fidelity.reason)
    review["brief_check"] = fidelity.model_dump()
    if not fidelity.ok:
        review.update(ok=False, repair=fidelity.repair, book=fidelity.reason)
