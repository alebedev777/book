from app.schemas import StoryBook, StoryPage
from app.story.models import _Prose, _Situation, _Spine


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
