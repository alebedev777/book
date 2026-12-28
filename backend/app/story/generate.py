from app.catalog import class_fact_stands
from app.characters.context import story_context
from app.config import get_settings
from app.generation.llm.moderation import moderate_text
from app.observability import observe
from app.generation.llm.prompts import GENERATION_PROMPT_REVISION, capture_prompts
from app.generation.llm.llm_json import model_for_prompt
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
    _rank_concepts,
    _require_pages,
)
from app.story.steps import (
    _brief_check,
    _choose,
    _concepts,
    _prose,
    _reviewed,
    _revise,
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
        run = _EditorialRun(common, audit, settings.story_max_attempts, verbose)
        try:
            generated = run.run()
            if settings.moderate_story_text:
                moderate_text("\n".join(page.text for page in generated.book.pages))
            return generated
        except StoryContractError as exc:
            run.attempt["contract_error"] = str(exc)
            raise StoryQualityError(audit) from exc
        finally:
            audit["prompts"] = list(used_prompts.values())


def _feedback(review: dict) -> dict:
    """Pass only actionable findings to the author, never the successful verdicts."""
    def reason(name: str, verdict: dict) -> str:
        if "scene_page" not in verdict:
            return verdict["reason"]
        basis, scene = verdict["basis_page"], verdict["scene_page"]
        pages = f"{basis} → {scene}" if basis and basis != scene else str(scene)
        return f"{name} (стр. {pages}): {verdict['reason']}"

    return {
        "repair": review["repair"],
        "book": review["book"],
        "checks": review["whole_code"],
        "reasons": list(dict.fromkeys(
            reason(name, verdict)
            for block in ("criteria", "child_editor", "sequence_editor", "meaning_editor")
            for name, verdict in review[block].items() if not verdict["ok"]
        )),
        "pages": {
            page["page"]: [page["problem"], page["fix"], *page["code"]]
            for page in review["pages"] if not page["ok"]
        },
    }


class _EditorialRun:
    """One budget shared by planning, editing and checking the finished book."""

    def __init__(self, common: dict, audit: dict, max_attempts: int, verbose: bool):
        self.common = common
        self.audit = audit
        self.max_attempts = min(2, max_attempts)
        self.verbose = verbose
        self.attempt = {"attempt": 1, "stage": "concepts"}
        audit["attempts"].append(self.attempt)

    def _correct(self, stage: str, feedback: dict) -> None:
        if len(self.audit["attempts"]) >= self.max_attempts:
            raise StoryQualityError(self.audit)
        _say(self.verbose, f"   доработка этапа {stage}…")
        self.attempt = {"attempt": 2, "stage": stage, "feedback": feedback}
        self.audit["attempts"].append(self.attempt)

    def _validated(self, stage: str, build):
        """A missing field only invalidates the response that omitted it."""
        try:
            return build("")
        except StoryContractError as exc:
            self.attempt["contract_error"] = str(exc)
            note = str(exc)[:300]
            self._correct(stage, {"format": note})
            return build(note)

    def _ideas(self, feedback: dict) -> list[tuple[dict, str]]:
        concepts = _concepts(**self.common, feedback_json=_dump(feedback))
        self.attempt["concepts"] = concepts.model_dump()
        selection = _choose(**self.common, concepts_json=_dump(self.attempt["concepts"]))
        self.attempt["selection"] = selection.model_dump()
        return _rank_concepts(concepts, selection)

    def _draft(self, choice: tuple[dict, str], feedback: dict, previous_plan=None):
        page_count = self.common["page_count"]
        concept, reason = choice
        self.attempt["selected"] = concept
        variables = {**self.common, "focus": reason, "feedback_json": _dump(feedback)}

        def build_situation(note):
            result = _situation(**variables, concept_json=_dump(concept), format_note=note)
            _ensure_situation(result, page_count)
            return result

        situation = self._validated("situation", build_situation)
        self.attempt["situation"] = situation.model_dump()
        variables["situation_json"] = _dump(self.attempt["situation"])
        page_moves = [1 + i * len(situation.moves) // page_count for i in range(page_count)]

        def build_spine(note):
            result = _spine(**variables, page_moves=page_moves, format_note=note)
            if result.hero_name.casefold() != self.common["child_name"].strip().casefold():
                raise StoryContractError("spine: неверное имя героя")
            _ensure_spine(result, page_count, situation, page_moves)
            return result

        spine = self._validated("spine", build_spine)
        self.attempt["spine"] = spine.model_dump()
        if previous_plan == (situation, spine):
            raise StoryContractError("Повтор отклонённого плана")
        # From here on each action, cause and consequence is in the page plan.
        variables["situation_json"] = _dump(situation.model_dump(exclude={"moves"}))
        variables["spine_json"] = _dump(self.attempt["spine"])
        prose = _prose(**variables)
        _require_pages(prose.pages, page_count, "prose")
        return situation, spine, prose, variables

    def _assess(self, situation, spine, prose, variables):
        def read(note):
            return _reviewed(
                prose, situation, spine, review_feedback=note,
                changed_pages=self.attempt.get("changed_pages"), **variables,
            )

        if self.attempt["stage"] == "review":
            verdict, book = read(_dump(self.attempt["feedback"]))
        else:
            verdict, book = self._validated("review", read)
        if verdict["ok"]:
            self._validated(
                "brief_check", lambda note: _brief_check(prose, verdict, variables, note)
            )
        self.attempt["final"] = self.audit["final"] = verdict
        return verdict, book

    def run(self) -> GeneratedStory:
        _say(self.verbose, "   три замысла и выбор…")
        options = self._ideas({})
        if not options:
            feedback = {"rejected": self.attempt["selection"]["candidates"]}
            self._correct("concepts", feedback)
            options = self._ideas(feedback)
            if not options:
                raise StoryQualityError(self.audit)

        _say(self.verbose, "   план, текст и проверка…")
        situation, spine, prose, variables = self._draft(options[0], {})
        verdict, book = self._assess(situation, spine, prose, variables)
        if not verdict["ok"]:
            feedback = _feedback(verdict)
            stage = verdict["repair"]
            if stage == "prose" and not feedback["pages"]:
                stage = "review"
            self._correct(stage, feedback)
            if stage == "prose":
                targets = sorted(feedback["pages"])
                variables["feedback_json"] = _dump(feedback)
                prose = _revise(prose, targets, **variables)
                self.audit["rewritten"] = True
                self.attempt["changed_pages"] = targets
            elif stage in ("plan", "concept"):
                if stage == "concept":
                    rejected = options[0][0]["premise"]
                    feedback["rejected"] = rejected
                    options = options[1:] or self._ideas(feedback)
                    options = [item for item in options if item[0]["premise"] != rejected]
                    if not options:
                        raise StoryQualityError(self.audit)
                else:
                    feedback["previous_moves"] = [move.action for move in situation.moves]
                previous = prose
                situation, spine, prose, variables = self._draft(
                    options[0], feedback, previous_plan=(situation, spine)
                )
                if stage == "concept" and prose.pages == previous.pages:
                    raise StoryContractError("Повтор отклонённого текста")
                self.audit["rewritten"] = True
            verdict, book = self._assess(situation, spine, prose, variables)
            if not verdict["ok"]:
                raise StoryQualityError(self.audit)
        return GeneratedStory(book, situation.model_dump(), spine.model_dump(), self.audit)
