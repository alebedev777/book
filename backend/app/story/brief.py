from app.story.models import _Situation

# Полоса одна на все возрасты: так сверстана картинка. Возраст меняет фразу в промпте.
_PAGE_LO, _PAGE_HI = 45, 65
_PAUSE_LO, _PAUSE_HI = 30, 45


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

