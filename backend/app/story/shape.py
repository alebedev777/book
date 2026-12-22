from app.schemas import StoryBook, StoryPage
from app.story.models import (
    StoryContractError,
    _Concepts,
    _Prose,
    _Selection,
    _Situation,
    _Spine,
)


def _book_from_prose(prose: _Prose, spine: _Spine, situation: _Situation) -> StoryBook:
    plans = {page.page: page for page in spine.pages}
    places = {item.id: item for item in situation.places}
    props = {item.id: item for item in situation.props}
    pages = []
    for page in sorted(prose.pages, key=lambda item: item.page):
        plan = plans[page.page]
        place = places[plan.location_id]
        pages.append(
            StoryPage(
                page=page.page,
                text=page.text.strip(),
                setting=f"{place.name}: {place.appearance}",
                props="; ".join(props[item].appearance for item in plan.prop_ids),
                prop_state=plan.prop_state,
            )
        )
    return StoryBook(
        title=prose.title.strip(), hero_name=prose.hero_name.strip(), pages=pages
    )


def _require_pages(pages: list, page_count: int, name: str) -> None:
    pages.sort(key=lambda item: item.page)
    numbers = [page.page for page in pages]
    if numbers != list(range(1, page_count + 1)):
        raise StoryContractError(f"{name}: страницы {numbers}, нужно 1..{page_count}")


def _rank_concepts(concepts: _Concepts, selection: _Selection) -> list[tuple[dict, str]]:
    ids = [candidate.id for candidate in concepts.candidates]
    reviewed = [candidate.id for candidate in selection.candidates]
    if len(set(ids)) != 3 or sorted(ids) != sorted(reviewed):
        raise StoryContractError(
            "concept_review: нужны три разных замысла и вердикт по каждому"
        )
    if selection.selected_id is None:
        return []
    selected = next((v for v in selection.candidates if v.id == selection.selected_id), None)
    if selected is None or (selected.premise_ok and not selected.ok):
        raise StoryContractError(
            "concept_review: выбран отклонённый или неизвестный замысел"
        )
    # A misplaced setting disqualifies both the first choice and any reserve idea.
    by_id = {idea.id: idea.model_dump() for idea in concepts.candidates}
    ranked = sorted(selection.candidates, key=lambda v: v.id != selected.id)
    return [(by_id[v.id], v.reason) for v in ranked if v.ok and v.premise_ok]


def _min_moves(page_count: int) -> int:
    pages_per_move = 2 if 8 <= page_count <= 10 else 3
    return max(2, (page_count + pages_per_move - 1) // pages_per_move)


def _ensure_situation(situation: _Situation, page_count: int) -> None:
    minimum = _min_moves(page_count)
    if not minimum <= len(situation.moves) <= page_count:
        raise StoryContractError(
            f"situation: moves содержит {len(situation.moves)} событий; "
            f"для {page_count} страниц нужно от {minimum} до {page_count}. "
            "Объедини связанные действия или добавь причинное событие."
        )
    for items in (situation.places, situation.props):
        if len({item.id for item in items}) != len(items):
            raise StoryContractError("situation: повторяющиеся id мира")


def _ensure_spine(
    spine: _Spine, page_count: int, situation: _Situation, page_moves: list[int] | None = None
) -> None:
    _require_pages(spine.pages, page_count, "spine")
    if spine.pause_page is not None:
        if not 2 <= spine.pause_page <= page_count:
            raise StoryContractError("spine: пауза должна следовать за событием")
        index = spine.pause_page - 1
        if spine.pages[index].move != spine.pages[index - 1].move:
            raise StoryContractError("spine: пауза начинает новый ход")
    moves = [page.move for page in spine.pages]
    if moves != sorted(moves) or set(moves) != set(range(1, len(situation.moves) + 1)):
        raise StoryContractError(
            f"spine: номера move по страницам {moves}; нужно использовать все "
            f"ходы 1..{len(situation.moves)} по порядку, без пропусков. "
            "move — номер события из situation.moves, а не номер страницы."
        )
    if any(moves.count(move) > 3 for move in set(moves)):
        raise StoryContractError("spine: один ход растянут больше чем на три страницы")
    if page_moves is not None and moves != page_moves:
        raise StoryContractError(f"spine: распределение событий должно быть {page_moves}")
    locations = {item.id for item in situation.places}
    props = {item.id for item in situation.props}
    for page in spine.pages:
        if page.location_id not in locations or not set(page.prop_ids) <= props:
            raise StoryContractError("spine: неизвестное место или предмет")
