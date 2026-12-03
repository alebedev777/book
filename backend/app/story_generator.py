import json
import re
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from app.catalog import class_fact_stands, format_class_brief, get_class
from app.config import get_settings
from app.llm_json import complete_json
from app.moderation import moderate_text
from app.observability import observe
from app.schemas import StoryBook, StoryPage


# Полоса одна на все возрасты: так сверстана картинка. Возраст меняет фразу в промпте.
_PAGE_LO, _PAGE_HI = 45, 65
_PAUSE_LO, _PAUSE_HI = 30, 45


def _page_word_range(age: int | None) -> tuple[int, int]:
    del age
    return _PAGE_LO, _PAGE_HI


class _Situation(BaseModel):
    place: str
    thing: str
    thing_en: str
    other_name: str = ""
    other_who: str = ""
    other_thing_en: str = ""
    moves: list[str]
    speech: str
    child_line: str


class _SpinePage(BaseModel):
    page: int
    move: int
    action: str
    because: str
    prop_state: str
    names_on_page: list[str]
    speech: bool = False


class _Spine(BaseModel):
    title: str
    hero_name: str
    pause_page: int
    pages: list[_SpinePage]


class _ProsePage(BaseModel):
    page: int
    text: str


class _Prose(BaseModel):
    title: str
    hero_name: str
    pages: list[_ProsePage]


@dataclass
class GeneratedStory:
    book: StoryBook
    situation: dict
    spine: dict
    review: dict


def _dump(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _parse(model: type[BaseModel], data: dict, name: str) -> BaseModel:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise RuntimeError(f"{name}_schema: {exc}") from exc


def _register_block(register: str, fact_stands: bool) -> str:
    if register == "wonder":
        text = (
            "Волшебство. В истории одно маленькое чудо. "
            "Оно не решает беду за героя. Волшебное слово, которое чинит всё, запрещено. "
            "Остальные поступки обычные."
        )
        if fact_stands:
            text += (
                " Чудо не отменяет факт класса: умерший не возвращается, "
                "долгая болезнь не проходит заклинанием, родители не съезжаются к последней странице, "
                "отличие не исчезает, уехавший не оказывается умершим."
            )
        return text
    return (
        "Как в жизни. Никаких чудес, говорящих предметов и магии. "
        "Вещи подчиняются обычной физике."
    )


def _client_block(problem: str) -> str:
    text = (problem or "").strip()
    if not text:
        return ""
    return (
        "=== История от клиента ===\n"
        "Родитель описал, что его беспокоит. Это и есть случай. "
        "Не подменяй его другой историей. Место и вещь бери только из этого рассказа.\n"
        f"{text}"
    )


def _words(text: str) -> int:
    return len(re.findall(r"\w+", text, flags=re.UNICODE))


def _name_present(name: str, text: str) -> bool:
    cleaned = name.strip().lower().replace("ё", "е")
    if not cleaned:
        return True
    haystack = text.lower().replace("ё", "е")
    stem = cleaned[:-1] if len(cleaned) > 3 else cleaned
    return stem in haystack


def _bare_zmei(text: str) -> bool:
    for match in re.finditer(r"змей", text, flags=re.IGNORECASE):
        window = text[max(0, match.start() - 12) : match.start()].lower()
        if "бумаж" not in window and "воздуш" not in window:
            return True
    return False


_LESSON_TITLES = {
    "ответственность",
    "сочувствие",
    "терпение",
    "честность",
    "смелость",
    "дружба",
    "гнев",
    "делиться",
    "доброта",
    "забота",
}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower().replace("ё", "е"))


def _name_label(title: str, names: list[str]) -> bool:
    words = re.findall(r"\w+", title, flags=re.UNICODE)
    if words and words[0] in {"про", "о", "об", "для"}:
        words = words[1:]
    if len(words) != 1:
        return False
    word = words[0]
    for name in names:
        stem = name[:-1] if len(name) > 3 else name[:2] or name
        if word == name or word.startswith(stem):
            return True
    return False


def _title_note(title: str, hero_name: str, child_name: str) -> str | None:
    cleaned = _norm(title)
    if not cleaned:
        return "пустое название: нужен образ вещи, места или поворота"
    reasons: list[str] = []
    if "приключен" in cleaned:
        reasons.append("«приключения»")
    if re.search(r"(сказка|история)\s+(про|о)\b", cleaned):
        reasons.append("«сказка про» или «история о»")
    names = [name for name in (_norm(hero_name), _norm(child_name)) if name]
    if _name_label(cleaned, names):
        reasons.append("имя как ярлык")
    words = re.findall(r"\w+", cleaned, flags=re.UNICODE)
    if len(words) == 1 and words[0] in _LESSON_TITLES:
        reasons.append("слово урока")
    if not reasons:
        return None
    listed = ", ".join(reasons)
    return f"название дешёвое ({listed}): нужен образ вещи, места или поворота"


_BANNED = (
    "понял, что",
    "поняла, что",
    "поняли, что",
    "уроком стало",
    "теперь он знает",
    "теперь она знает",
    "уметь ждать",
)


def _world(situation: _Situation, hero_name: str) -> str:
    lines = [
        f"Место: {situation.place}",
        f"Вещь: {situation.thing}",
        f"Герой: {hero_name}",
    ]
    other = situation.other_name.strip()
    if other:
        who = situation.other_who.strip()
        lines.append(f"Второй человек: {other}, {who}" if who else f"Второй человек: {other}")
    if situation.speech.strip():
        lines.append(f"Как говорят: {situation.speech.strip()}")
    if situation.child_line.strip():
        lines.append(f"Фраза героя, один раз, его ртом: {situation.child_line.strip()}")
    return "\n".join(lines)


def _word_bounds(page_number: int, pause_page: int) -> tuple[int, int, str]:
    if page_number == pause_page:
        return _PAUSE_LO, _PAUSE_HI, "пауза"
    return _PAGE_LO, _PAGE_HI, "страница"


def _line_heard(line: str, text: str) -> bool:
    words = [word for word in re.findall(r"\w+", _norm(line)) if len(word) > 2]
    if not words:
        return True
    haystack = _norm(text)
    hits = sum(1 for word in words if (word[:-1] if len(word) > 4 else word) in haystack)
    return hits >= max(1, (len(words) + 1) // 2)


def _code_notes(
    book: StoryBook,
    situation: _Situation,
    spine: _Spine,
    *,
    child_name: str,
) -> tuple[list[list[str]], list[str]]:
    per_page: list[list[str]] = []
    whole: list[str] = []
    title_note = _title_note(book.title, book.hero_name, child_name)
    if title_note:
        whole.append(title_note)
    if _bare_zmei(book.title):
        whole.append("в названии голое «змей»")
    page_one_names = spine.pages[0].names_on_page if spine.pages else []
    other = situation.other_name.strip()
    other_on_first = bool(other) and any(_name_present(other, name) for name in page_one_names)
    for index, page in enumerate(book.pages):
        notes: list[str] = []
        count = _words(page.text)
        lo, hi, kind = _word_bounds(index + 1, spine.pause_page)
        if count > hi:
            notes.append(f"{count} слов, потолок {hi} ({kind}): сократи, второе событие не добавляй")
        elif count < lo:
            notes.append(
                f"{count} слов, нужно {lo}–{hi} ({kind}): добавь одну примету или реплику хода, не новое событие"
            )
        if spine.pages[index].speech and "«" not in page.text:
            notes.append("речевая страница без реплики: впиши реплику из хода")
        lowered = page.text.lower()
        for phrase in _BANNED:
            if phrase in lowered:
                notes.append(f"запрещённая формулировка «{phrase}»")
        if _bare_zmei(page.text):
            notes.append("голое «змей» вместо «бумажный змей»")
        if "кров" in lowered:
            notes.append("в тексте есть кровь")
        if index == 0 and other_on_first and not _name_present(other, page.text):
            notes.append(f"на первой странице нет имени {other}")
        per_page.append(notes)
    heard = "\n".join(page.text for page in book.pages)
    if situation.child_line.strip() and not _line_heard(situation.child_line, heard):
        whole.append("фраза героя из карточки не звучит его ртом")
    return per_page, whole


def _normalize_review(data: dict, page_count: int) -> dict:
    incoming = data.get("pages") or []
    by_page: dict[int, dict] = {}
    if isinstance(incoming, list):
        for item in incoming:
            if isinstance(item, dict) and item.get("page") is not None:
                by_page[int(item["page"])] = item
    pages = []
    for number in range(1, page_count + 1):
        item = by_page.get(number, {})
        present = number in by_page
        problem = str(item.get("problem") or "").strip()
        fix = str(item.get("fix") or "").strip()
        ok = bool(item.get("ok")) if present else False
        if not present:
            problem = "вердикт по этой странице не пришёл"
        if problem:
            ok = False
        pages.append({"page": number, "ok": ok, "problem": problem, "fix": fix})
    whole_ok = bool(data.get("ok")) and all(page["ok"] for page in pages)
    return {
        "ok": whole_ok,
        "book": str(data.get("book") or "").strip(),
        "pages": pages,
        "adult_note": str(data.get("adult_note") or "").strip(),
    }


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
    if any(not page["ok"] for page in review["pages"]) or whole_code:
        review["ok"] = False
    review["whole_code"] = "; ".join(whole_code)
    return review


def _review_for_model(review: dict) -> dict:
    return {
        "ok": review["ok"],
        "book": review["book"],
        "whole_code": review.get("whole_code", ""),
        "pages": [
            {
                "page": page["page"],
                "ok": page["ok"],
                "problem": page["problem"],
                "fix": page["fix"],
                "code": page.get("code", []),
            }
            for page in review["pages"]
        ],
    }


def _book_from_prose(prose: _Prose, adult_note: str) -> StoryBook:
    pages = [
        StoryPage(page=page.page, text=page.text.strip())
        for page in sorted(prose.pages, key=lambda item: item.page)
    ]
    return StoryBook(
        title=prose.title.strip(),
        hero_name=prose.hero_name.strip(),
        pages=pages,
        adult_note=adult_note.strip(),
    )


def _require_pages(pages: list, page_count: int, name: str) -> None:
    pages.sort(key=lambda item: item.page)
    numbers = [page.page for page in pages]
    if numbers != list(range(1, page_count + 1)):
        raise RuntimeError(f"{name}: страницы {numbers}, нужно 1..{page_count}")


def _prepare_spine(data: dict) -> dict:
    for page in data.get("pages") or []:
        if not isinstance(page, dict):
            continue
        names = page.get("names_on_page")
        if names is None:
            page["names_on_page"] = []
        elif isinstance(names, str):
            page["names_on_page"] = [part.strip() for part in names.split(",") if part.strip()]
        speech = page.get("speech")
        if isinstance(speech, str):
            page["speech"] = speech.strip().lower() in {"true", "1", "yes", "да"}
    return data


def _ensure_situation(situation: _Situation, move_count: int) -> None:
    moves = [move.strip() for move in situation.moves]
    if len(moves) != move_count or any(not move for move in moves):
        raise RuntimeError(f"situation: ходов {len([move for move in moves if move])}, нужно {move_count}")
    situation.moves = moves
    if not situation.speech.strip() or not situation.child_line.strip():
        raise RuntimeError("situation: пустые speech или child_line")


def _ensure_spine(spine: _Spine, page_count: int, move_count: int) -> None:
    _require_pages(spine.pages, page_count, "spine")
    if not 1 <= spine.pause_page <= page_count:
        raise RuntimeError(f"spine: pause_page {spine.pause_page}")
    if not any(page.speech for page in spine.pages):
        raise RuntimeError("spine: нет страницы, где говорят")
    moves = [page.move for page in spine.pages]
    if any(move < 1 or move > move_count for move in moves):
        raise RuntimeError(f"spine: ход вне 1..{move_count}")
    if moves != sorted(moves):
        raise RuntimeError(f"spine: ходы переставлены {moves}")
    missing = [number for number in range(1, move_count + 1) if number not in moves]
    if missing:
        raise RuntimeError(f"spine: нет ходов {missing}")
    counts: dict[int, int] = {}
    for move in moves:
        counts[move] = counts.get(move, 0) + 1
    stretched = [move for move, count in counts.items() if count > 3]
    if stretched:
        raise RuntimeError(f"spine: ход растянут больше чем на три страницы {stretched}")


def _say(verbose: bool, message: str) -> None:
    if verbose:
        print(message, flush=True)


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
    words_lo, words_hi = _page_word_range(child_age)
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
