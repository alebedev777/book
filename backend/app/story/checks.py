import re

from app.schemas import StoryBook
from app.story.brief import _PAGE_HI, _PAGE_LO, _PAUSE_HI, _PAUSE_LO
from app.story.models import _Situation, _Spine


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
