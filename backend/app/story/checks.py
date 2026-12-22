import re

from app.schemas import StoryBook
from app.story.models import StoryContractError, _Review, _Spine, _parse


def _words(text: str) -> int:
    return len(re.findall(r"\w+", text, flags=re.UNICODE))


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower().replace("ё", "е"))


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[\w-]+", _norm(text)))


_BANNED = ("уроком стало", "теперь он знает", "теперь она знает")


def _code_notes(
    book: StoryBook,
    spine: _Spine,
    *,
    max_words: int,
    theme_id: str | None = None,
    parent_request: str = "",
) -> tuple[list[list[str]], list[str]]:
    per_page: list[list[str]] = []
    whole: list[str] = []
    if book.hero_name != spine.hero_name:
        whole.append("имя героя отличается от принятого плана")
    for page, planned in zip(book.pages, spine.pages, strict=True):
        notes: list[str] = []
        count = _words(page.text)
        if count > max_words:
            notes.append(
                f"{count} слов, максимум {max_words}: сократи без потери события"
            )
        if planned.speech and not any(mark in page.text for mark in ("«", "—", '"')):
            notes.append("в запланированном диалоге нет прямой речи")
        lowered = page.text.lower()
        foreign = {
            token for token in _tokens(page.text) - _tokens(parent_request)
            if re.search(r"[a-z]{2,}|[а-я][a-z]|[a-z][а-я]", token)
        }
        if foreign:
            notes.append("Проверь случайную вставку на латинице в русском тексте: " + ", ".join(sorted(foreign)))
        for phrase in _BANNED:
            if phrase in lowered:
                notes.append(f"явное нравоучение «{phrase}»")
        # Не путать кровь с кроватью, кровлей или сокровищем.
        if re.search(r"\bкров(?:ь|и|ью)\b", lowered):
            notes.append("кровь: убери натуралистичную деталь")
        per_page.append(notes)
    if theme_id == "death":
        # Explicit requirement of this catalog class; do not let an LLM waive it as "implied".
        mentions = re.findall(
            r"\bумер(?:ла|ло|ли)?\b", " ".join(page.text for page in book.pages).lower()
        )
        if len(mentions) != 1:
            whole.append(
                "факт смерти должен быть назван прямо один раз: умер/умерла/умерло/умерли"
            )
    return per_page, whole


def _normalize_review(data: dict, page_count: int) -> dict:
    review = _parse(_Review, data, "review").model_dump()
    numbers = [page["page"] for page in review["pages"]]
    if sorted(numbers) != list(range(1, page_count + 1)):
        raise StoryContractError("review: нужен один вердикт по каждой странице")
    review["pages"].sort(key=lambda page: page["page"])
    for name in ("motivation", "setup", "emotional_payoff"):
        check = review["sequence_editor"][name]
        basis, scene = check["basis_page"], check["scene_page"]
        if not 1 <= scene <= page_count or (basis is not None and not 1 <= basis <= scene):
            raise StoryContractError(f"review: {name} требует страницы основания и действия по порядку")
        if check["ok"] and basis is None:
            raise StoryContractError(f"review: {name} принят без основания в тексте")
    if not review["premise_ok"]:
        review.update(ok=False, repair="concept")
    for page in review["pages"]:
        if page["problem"].strip():
            page["ok"] = False
    failed_criteria = [
        name for name, verdict in review["criteria"].items() if not verdict["ok"]
    ]
    failed_criteria.extend(
        f"sequence_editor.{name}" for name, verdict in review["sequence_editor"].items()
        if not verdict["ok"]
    )
    failed_criteria.extend(
        f"child_editor.{name}"
        for name, verdict in review["child_editor"].items()
        if not verdict["ok"]
    )
    failed_criteria.extend(
        f"meaning_editor.{name}"
        for name, verdict in review["meaning_editor"].items()
        if not verdict["ok"]
    )
    review["ok"] = (
        review["ok"]
        and not failed_criteria
        and all(page["ok"] for page in review["pages"])
        and review["repair"] == "none"
    )
    if not review["ok"]:
        # Изменение замысла/плана нельзя подменить косметической правкой текста.
        local_criteria = {
            "sequence_editor.pacing", "meaning_editor.age_fit",
            "non_didactic", "child_editor.non_didactic",
        }
        payoff = review["sequence_editor"]["emotional_payoff"]
        if not payoff["ok"] and not review["pages"][payoff["scene_page"] - 1]["ok"]:
            local_criteria.update({"sequence_editor.emotional_payoff", "ending", "child_editor.ending"})
        local = (
            review["repair"] == "prose"
            and any(not page["ok"] for page in review["pages"])
            and set(failed_criteria) <= local_criteria
        )
        if failed_criteria and not local and review["repair"] in ("none", "prose"):
            review["repair"] = "plan"
        elif review["repair"] == "none":
            review["repair"] = "prose"
    return review


def _attach_pages(
    review: dict,
    *,
    texts: list[str],
    code_pages: list[list[str]],
    whole_code: list[str],
) -> dict:
    for page in review["pages"]:
        notes = code_pages[page["page"] - 1]
        page["text"] = texts[page["page"] - 1]
        page["code"] = notes
        if notes:
            page["ok"] = False
    repeated = len({_norm(text) for text in texts}) != len(texts)
    if repeated:
        whole_code.append(
            "страницы дословно повторяются: пересмотри развитие сцены"
        )
        if review["repair"] != "concept":
            review["repair"] = "plan"
    if any(not page["ok"] for page in review["pages"]) or whole_code:
        review["ok"] = False
        if review["repair"] == "none":
            review["repair"] = "prose"
    review["whole_code"] = "; ".join(whole_code)
    return review
