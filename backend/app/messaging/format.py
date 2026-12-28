from html import escape

from app.messaging.constants import (
    BOOK_ADULT_EMPTY,
    BOOK_ADULT_HEADING,
    BOOK_FAIL_GIFT,
    BOOK_FAIL_PAID,
    BOOK_FAIL_SUB,
    GIFT_READY_CAPTION,
    IDEA_PUSH_HINT,
    IDEA_PUSH_TITLE,
)


def h(value: object) -> str:
    return escape(str(value), quote=False)


def suggestion_text(topic: str, why: str) -> str:
    return f"{IDEA_PUSH_TITLE}\n\n<b>{h(topic)}</b>\n\n{h(why)}\n\n{IDEA_PUSH_HINT}"


def book_fail_text(*, gift: bool, subscription: bool) -> str:
    if gift:
        return BOOK_FAIL_GIFT
    if subscription:
        return BOOK_FAIL_SUB
    return BOOK_FAIL_PAID


def book_delivery_caption(*, title: str, adult_note: str, gift: bool = False) -> str:
    lines = [f"<b>«{h(title.strip())}»</b>", "", BOOK_ADULT_HEADING, ""]
    note = adult_note.strip()
    lines.append(h(note) if note else BOOK_ADULT_EMPTY)
    caption = "\n".join(lines)
    if gift:
        caption = GIFT_READY_CAPTION + caption
    if len(caption) > 1024:
        return caption[:1021] + "…"
    return caption