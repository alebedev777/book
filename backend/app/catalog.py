import json
from functools import lru_cache

from pydantic import AliasChoices, BaseModel, Field

from app.config import get_settings
from app.schemas import ClassOut, DoorOut, StyleOut, ThemeOut


class _Class(ClassOut):
    learning_goal: str = Field(validation_alias=AliasChoices("learning_goal", "line"))
    floor: str = ""
    ceiling: str = ""
    speech: str = ""
    story_beats: list[str] = Field(default_factory=list)


class _Door(BaseModel):
    id: str
    title_ru: str
    line: str
    classes: list[_Class]


@lru_cache
def load_doors(filename: str = "doors.json") -> tuple[_Door, ...]:
    settings = get_settings()
    raw = json.loads((settings.shared_dir / filename).read_text(encoding="utf-8"))
    return tuple(_Door.model_validate(item) for item in raw)


def load_public_doors() -> list[DoorOut]:
    return [DoorOut.model_validate(door.model_dump()) for door in load_doors()]


def get_class(class_id: str) -> tuple[_Door, _Class] | None:
    for filename in ("doors.json", "doors_legacy.json"):
        for door in load_doors(filename):
            for item in door.classes:
                if item.id == class_id:
                    return door, item
    return None


def load_themes() -> list[ThemeOut]:
    themes: list[ThemeOut] = []
    for _door, item in _iter_classes():
        themes.append(
            ThemeOut(
                id=item.id,
                title_ru=item.title_ru,
                learning_goal=item.learning_goal,
                age_range=item.age_range,
                story_beats=item.story_beats,
            )
        )
    return themes


def _iter_classes():
    for door in load_doors():
        for item in door.classes:
            yield door, item


@lru_cache
def load_styles() -> list[StyleOut]:
    settings = get_settings()
    raw = json.loads((settings.shared_dir / "styles.json").read_text(encoding="utf-8"))
    return [StyleOut.model_validate({"id": x["id"], "title_ru": x["title_ru"]}) for x in raw]


def get_theme_title(theme_id: str | None) -> str:
    if not theme_id:
        return ""
    theme = get_theme_by_id(theme_id)
    return theme.title_ru if theme else theme_id


def get_theme_by_id(theme_id: str) -> ThemeOut | None:
    found = get_class(theme_id)
    return ThemeOut.model_validate(found[1].model_dump()) if found else None


def get_theme_learning_goal(theme_id: str) -> str | None:
    found = get_class(theme_id)
    return found[1].learning_goal if found else None


def format_class_brief(
    class_id: str,
    *,
    who: str = "",
    scene: str = "",
    child_age: int | None = None,
) -> str | None:
    found = get_class(class_id)
    if not found:
        return None
    door, item = found
    supportive = item.fact_stands or item.weight == "adult"
    lines = [
        f"Дверь (не произносить в сказке): {door.title_ru}",
        f"Класс: {item.title_ru}",
    ]
    if item.detail_optional:
        lines.extend([
            f"Обязательное событие: {item.line}",
            f"Завязка семьи: {item.promise}",
            "Сохрани мир и действие. Подстрой речь и участие под возраст. Имена и близких бери из заказа.",
        ])
        if child_age is not None:
            if child_age <= 3:
                lines.append("Для малыша покажи одно простое действие и знакомый повторяющийся жест.")
            elif child_age <= 6:
                lines.append("Дай дошкольнику короткий диалог и посильный выбор.")
            else:
                lines.append("Дай школьнику самостоятельное решение и возможность предложить свой способ.")
        if scene in item.focus_options:
            lines.append(f"Чему уделить больше места: {scene}")
    else:
        lines.extend([f"Пол события: {item.floor}", f"Потолок события: {item.ceiling}"])
    if supportive:
        lines.append(f"Смысл бережной истории: {item.learning_goal}")
    who_title = next((option.title_ru for option in item.who if option.id == who), "")
    who_text = who.strip()
    if who_title:
        lines.append(f"Кто, и это нельзя подменить: {who_title}")
    elif who_text and item.who:
        lines.append(f"Кто, словами клиента, и это нельзя подменить: {who_text}")
    if item.ask_scene and scene == "image":
        lines.append(
            "Сцена через зверя или предмет. Факт называется прямым словом один раз. "
            "Образ этого слова не заменяет."
        )
    elif item.ask_scene and scene not in ("", "literal"):
        lines.append(
            f"Сцена так, как описал клиент: {scene.strip()}. "
            "Факт называется прямым словом один раз. "
            "Образ этого слова не заменяет и факт не отменяет."
        )
    elif item.ask_scene:
        lines.append(
            "Сцена буквальная: это происходит в обычном месте ребёнка. "
            "Факт называется прямым словом."
        )
    if item.weight == "adult" and child_age is not None and child_age <= 4:
        lines.append(
            "Возраст четыре года или меньше. Ходы короткие: один факт, "
            "одно чувство, следующее обычное утро."
        )
    if item.fact_stands:
        lines.append(
            "Факт класса для сюжета стоит. Чудо может сменить одежду истории и не отменяет факт."
        )
    if supportive and item.speech.strip():
        lines.append(f"Как говорят: {item.speech.strip()}")
    if item.detail_optional:
        return "\n".join(lines)
    lines.append(
        "Это границы темы, а не готовый сюжет. Придумай собственную причинную цепочку, "
        "в которой у героя есть личное желание и его решения меняют ситуацию."
    )
    return "\n".join(lines)


def class_fact_stands(class_id: str | None) -> bool:
    if not class_id:
        return False
    found = get_class(class_id)
    return bool(found and found[1].fact_stands)


def get_style_prompt(style_id: str) -> str | None:
    settings = get_settings()
    raw = json.loads((settings.shared_dir / "styles.json").read_text(encoding="utf-8"))
    for s in raw:
        if s["id"] == style_id:
            return s["style_prompt"]
    return None


def get_style_illustration_brief(style_id: str) -> str | None:
    prompt = get_style_prompt(style_id)
    if not prompt:
        return None
    for s in load_styles():
        if s.id == style_id:
            return f"Style «{s.title_ru}». {prompt}"
    return prompt


def load_page_image_prompt() -> str:
    return _load_prompt("image_page.md")


def load_cover_image_prompt() -> str:
    return _load_prompt("image_cover.md")


def _load_prompt(name: str) -> str:
    settings = get_settings()
    return (settings.shared_dir / "prompts" / name).read_text(encoding="utf-8")
