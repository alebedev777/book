from app.catalog import class_fact_stands, format_class_brief, get_class
from app.config import get_settings
from app.moderation import moderate_text
from app.observability import observe
from app.story.brief import _PAGE_HI, _PAGE_LO, _PAUSE_HI, _PAUSE_LO, _client_block, _register_block, _world
from app.story.checks import _review_for_model
from app.story.models import GeneratedStory, _dump
from app.story.shape import _ensure_situation, _ensure_spine, _require_pages
from app.story.steps import _prose, _reviewed, _rewrite, _situation, _spine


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
) -> GeneratedStory:
    age_hint = str(child_age) if child_age else "4–8"
    words_lo, words_hi = _PAGE_LO, _PAGE_HI
    found = get_class(theme_id) if theme_id else None
    move_count = len(found[1].story_beats) if found else 4
    goal = found[1].learning_goal if found else learning_goal
    meaning_block = f"Смысл для автора, в тексте не произносить: {goal}"
    theme_brief = (
        format_class_brief(theme_id, who=who, scene=scene, child_age=child_age) if theme_id else None
    )
    narrative_block = theme_brief or f"Тема для автора (не произносить в сказке): {learning_goal}"
    shared = {
        "page_count": page_count,
        "child_name": child_name,
        "age_hint": age_hint,
        "narrative_block": narrative_block,
    }

    _say(verbose, "   ситуация…")
    situation = _situation(
        **shared,
        move_count=move_count,
        client_block=_client_block(problem),
        register_block=_register_block(register, class_fact_stands(theme_id)),
    )
    _ensure_situation(situation, move_count)
    situation_json = _dump(situation.model_dump())

    _say(verbose, "   план страниц…")
    spine = _spine(**shared, move_count=move_count, situation_json=situation_json)
    _ensure_spine(spine, page_count, len(situation.moves))
    spine_json = _dump(spine.model_dump())

    prose_vars = {
        "page_count": page_count,
        "child_name": child_name,
        "age_hint": age_hint,
        "words_lo": words_lo,
        "words_hi": words_hi,
        "pause_lo": _PAUSE_LO,
        "pause_hi": _PAUSE_HI,
        "meaning_block": meaning_block,
        "spine_json": spine_json,
        "world": _world(situation, spine.hero_name.strip() or child_name),
    }
    _say(verbose, "   текст…")
    prose = _prose(**prose_vars)
    _require_pages(prose.pages, page_count, "prose")

    _say(verbose, "   проверка всех страниц…")
    draft, book = _reviewed(
        prose,
        situation,
        spine,
        page_count=page_count,
        age_hint=age_hint,
        meaning_block=meaning_block,
        situation_json=situation_json,
        spine_json=spine_json,
        child_name=child_name,
    )
    weak = [page["page"] for page in draft["pages"] if not page["ok"]]
    _say(verbose, f"   диагноз по всем страницам: {weak or 'без дыр'}")
    review: dict = {"rewritten": False, "draft": draft, "final": draft}

    if not draft["ok"]:
        _say(verbose, "   переписываю книгу по диагнозу целиком…")
        rewritten = _rewrite(
            **prose_vars,
            prose_json=_dump(prose.model_dump()),
            review_json=_dump(_review_for_model(draft)),
        )
        _require_pages(rewritten.pages, page_count, "rewrite")
        _say(verbose, "   проверка переписанной книги…")
        final, book = _reviewed(
            rewritten,
            situation,
            spine,
            page_count=page_count,
            age_hint=age_hint,
            meaning_block=meaning_block,
            situation_json=situation_json,
            spine_json=spine_json,
            child_name=child_name,
        )
        review = {"rewritten": True, "draft": draft, "final": final}

    settings = get_settings()
    if settings.moderate_story_text:
        moderate_text("\n".join(page.text for page in book.pages))

    return GeneratedStory(
        book=book,
        situation=situation.model_dump(),
        spine=spine.model_dump(),
        review=review,
    )
