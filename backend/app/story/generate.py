from app.catalog import class_fact_stands, format_class_brief, get_class
from app.config import get_settings
from app.moderation import moderate_text
from app.observability import observe
from app.prompts import GENERATION_PROMPT_REVISION, capture_prompts
from app.story.brief import (
    _client_block,
    _purpose_block,
    _register_block,
    _theme_guidance,
    _word_budget,
)
from app.story.checks import _review_for_model, _tokens
from app.story.models import (
    GeneratedStory,
    StoryContractError,
    StoryQualityError,
    _dump,
)
from app.story.shape import (
    _ensure_situation,
    _ensure_spine,
    _min_moves,
    _require_pages,
    _select_concept,
)
from app.story.steps import (
    _choose,
    _concepts,
    _prose,
    _reviewed,
    _rewrite,
    _situation,
    _spine,
)


def _say(verbose: bool, message: str) -> None:
    if verbose:
        print(message, flush=True)


@observe(name="story_text")
def generate_story(
    *,
    child_name: str,
    child_age: int | None,
    learning_goal: str,
    theme_id: str | None,
    page_count: int,
    problem: str = "",
    register: str = "life",
    who: str = "",
    scene: str = "",
    character_bible: str = "",
    verbose: bool = False,
) -> GeneratedStory:
    settings = get_settings()
    if not 2 <= page_count <= settings.max_pages:
        raise ValueError(f"page_count должен быть от 2 до {settings.max_pages}")
    word_guidance, max_words = _word_budget(child_age)
    found = get_class(theme_id) if theme_id else None
    if found and not (found[1].fact_stands or found[1].weight == "adult"):
        meaning = (
            f"Тема: {found[1].title_ru}. Это обстоятельство личного дела героя, "
            "а не задание показать полезное поведение. Герой не обязан назвать чувство, "
            "освоить приём или продемонстрировать исправление."
        )
    else:
        goal = found[1].learning_goal if found else learning_goal
        meaning = f"Смысл для автора, не готовая мораль: {goal}"
    theme_brief = (
        format_class_brief(theme_id, who=who, scene=scene, child_age=child_age)
        if theme_id
        else None
    )
    common = {
        "page_count": page_count,
        "min_moves": _min_moves(page_count),
        "theme_id": theme_id,
        "child_name": child_name,
        "age_hint": str(child_age) if child_age else "4–6",
        "narrative_block": (
            theme_brief or f"Тема и границы запроса: {learning_goal}"
        ) + _theme_guidance(theme_id),
        "meaning_block": meaning,
        "client_block": _client_block(problem),
        "parent_request": problem.strip(),
        "register_block": _register_block(register, class_fact_stands(theme_id)),
        "purpose_block": _purpose_block(theme_id),
        "character_bible": character_bible
        or "Внешность не задана. Не делай одежду причиной сюжетного действия.",
        "word_guidance": word_guidance,
        "max_words": max_words,
    }
    audit = {
        "prompt_version": GENERATION_PROMPT_REVISION,
        "model": settings.openai_chat_model,
        "attempts": [],
        "rewritten": False,
    }
    with capture_prompts() as used_prompts:
        try:
            generated = _draft_book(common, audit, settings.story_max_attempts, verbose)
            if settings.moderate_story_text:
                moderate_text("\n".join(page.text for page in generated.book.pages))
            return generated
        finally:
            audit["prompts"] = list(used_prompts.values())


def _draft_book(
    common: dict, audit: dict, max_attempts: int, verbose: bool
) -> GeneratedStory:
    selected = None
    feedback: dict = {}
    page_count = common["page_count"]
    for number in range(1, max_attempts + 1):
        attempt: dict = {"attempt": number}
        audit["attempts"].append(attempt)
        try:
            if selected is None:
                _say(verbose, f"   попытка {number}: три замысла и выбор…")
                concepts = _concepts(**common, feedback_json=_dump(feedback))
                selection = _choose(
                    **common, concepts_json=_dump(concepts.model_dump())
                )
                attempt["concepts"] = concepts.model_dump()
                attempt["selection"] = selection.model_dump()
                selected = _select_concept(concepts, selection)
                if selected is None:
                    feedback = {
                        "rejected_concepts": concepts.model_dump(),
                        "selection": selection.model_dump(),
                    }
                    continue
            attempt["selected"] = selected.model_dump()
            _say(verbose, f"   попытка {number}: причинный план и общий мир…")
            situation = _situation(
                **common,
                concept_json=_dump(selected.model_dump()),
                feedback_json=_dump(feedback),
            )
            attempt["situation"] = situation.model_dump()
            request_words = _tokens(common["parent_request"])
            if any(not forms or forms[0].casefold().replace("ё", "е") not in request_words
                   for forms in situation.required_words):
                raise StoryContractError("situation: ключевое слово должно быть взято из заявки родителя")
            _ensure_situation(situation, page_count)
            situation_json = _dump(situation.model_dump())
            move_count = len(situation.moves)
            page_moves = [1 + i * move_count // page_count for i in range(page_count)]
            spine = _spine(
                **common,
                situation_json=situation_json,
                feedback_json=_dump(feedback),
                page_moves=page_moves,
            )
            attempt["spine"] = spine.model_dump()
            if spine.hero_name.casefold() != common["child_name"].strip().casefold():
                raise StoryContractError("spine: верни имя героя из заказа")
            _ensure_spine(spine, page_count, situation, page_moves)
            variables = {
                **common,
                "situation_json": situation_json,
                "spine_json": _dump(spine.model_dump()),
            }

            _say(verbose, "   цельный текст и редакторская проверка…")
            prose = _prose(**variables)
            _require_pages(prose.pages, page_count, "prose")
            draft, book = _reviewed(prose, situation, spine, **variables)
            attempt["draft"] = draft
            audit.setdefault("draft", draft)
            final = draft
            if not draft["ok"] and draft["repair"] == "prose":
                _say(verbose, "   правка прозы по замечаниям…")
                rewritten = _rewrite(
                    **variables,
                    prose_json=_dump(prose.model_dump()),
                    review_json=_dump(_review_for_model(draft)),
                )
                _require_pages(rewritten.pages, page_count, "rewrite")
                final, book = _reviewed(rewritten, situation, spine, **variables)
                audit["rewritten"] = True
            attempt["final"] = final
            audit["final"] = final
            if final["ok"]:
                return GeneratedStory(
                    book=book,
                    situation=situation.model_dump(),
                    spine=spine.model_dump(),
                    review=audit,
                )
            feedback = {
                "previous_concept": selected.model_dump(),
                "previous_plan": spine.model_dump(),
                "review": _review_for_model(final),
            }
            if final["repair"] == "concept":
                selected = None
            _say(verbose, f"   история отклонена: {final['repair']}")
        except StoryContractError as exc:
            attempt["contract_error"] = str(exc)
            feedback = {
                "previous_concept": selected.model_dump()
                if selected is not None
                else None,
                "contract_error": str(exc),
            }
            _say(verbose, f"   invalid artifact: {exc}")
    raise StoryQualityError(audit)
