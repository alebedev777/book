from app.catalog import class_fact_stands
from app.child_context import story_context
from app.config import get_settings
from app.moderation import moderate_text
from app.observability import observe
from app.prompts import GENERATION_PROMPT_REVISION, capture_prompts
from app.llm_json import model_for_prompt
from app.story.brief import (
    _client_block,
    _purpose_block,
    _register_block,
    _theme_blocks,
    _word_budget,
)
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
    verbose: bool = False,
    child_context: dict | None = None,
) -> GeneratedStory:
    settings = get_settings()
    if not 2 <= page_count <= settings.max_pages:
        raise ValueError(f"page_count должен быть от 2 до {settings.max_pages}")
    word_guidance, max_words = _word_budget(child_age)
    narrative, meaning = _theme_blocks(theme_id, learning_goal, problem, who, scene, child_age)
    common = {
        "page_count": page_count,
        "min_moves": _min_moves(page_count),
        "theme_id": theme_id,
        "child_name": child_name,
        "age_hint": str(child_age) if child_age else "4–6",
        "narrative_block": narrative,
        "meaning_block": meaning,
        "client_block": _client_block(problem) + story_context(child_context),
        "parent_request": problem.strip(),
        "register_block": _register_block(register, class_fact_stands(theme_id)),
        "purpose_block": _purpose_block(theme_id),
        "word_guidance": word_guidance,
        "max_words": max_words,
    }
    audit = {
        "prompt_version": GENERATION_PROMPT_REVISION,
        "model": model_for_prompt("prose", settings),
        "attempts": [],
        "rewritten": False,
    }
    with capture_prompts() as used_prompts:
        try:
            generated = _draft_book(common, audit, verbose)
            if settings.moderate_story_text:
                moderate_text("\n".join(page.text for page in generated.book.pages))
            return generated
        finally:
            audit["prompts"] = list(used_prompts.values())


def _draft_book(common: dict, audit: dict, verbose: bool) -> GeneratedStory:
    page_count = common["page_count"]
    attempt = {"attempt": 1}
    audit["attempts"].append(attempt)
    try:
        _say(verbose, "   три замысла и выбор…")
        concepts = _concepts(**common)
        attempt["concepts"] = concepts.model_dump()
        selection = _choose(**common, concepts_json=_dump(attempt["concepts"]))
        attempt["selection"] = selection.model_dump()
        selected = _select_concept(concepts, selection)
        if selected is None:
            raise StoryQualityError(audit)
        attempt["selected"] = selected.model_dump()

        _say(verbose, "   причинный план и общий мир…")
        situation = _situation(**common, concept_json=_dump(attempt["selected"]))
        attempt["situation"] = situation.model_dump()
        _ensure_situation(situation, page_count)
        page_moves = [1 + i * len(situation.moves) // page_count for i in range(page_count)]
        variables = {**common, "situation_json": _dump(attempt["situation"])}
        spine = _spine(**variables, page_moves=page_moves)
        attempt["spine"] = spine.model_dump()
        if spine.hero_name.casefold() != common["child_name"].strip().casefold():
            raise StoryContractError("spine: неверное имя героя")
        _ensure_spine(spine, page_count, situation, page_moves)
        variables["spine_json"] = _dump(attempt["spine"])

        _say(verbose, "   текст и редакторская проверка…")
        prose = _prose(**variables)
        _require_pages(prose.pages, page_count, "prose")
        final, book = _reviewed(prose, situation, spine, **variables)
        attempt["final"] = audit["final"] = final
        if not final["ok"]:
            raise StoryQualityError(audit)
        return GeneratedStory(book, attempt["situation"], attempt["spine"], audit)
    except StoryContractError as exc:
        attempt["contract_error"] = str(exc)
        raise StoryQualityError(audit) from exc
