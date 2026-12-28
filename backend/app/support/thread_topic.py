import re

GENERAL_TOPIC_ID = 1
TOPIC_NAME_LIMIT = 128
MARK_PROBLEM = "problem"
MARK_SUGGESTION = "suggestion"
SUPPORT_ICON = "5379748062124056162"
IDEA_ICON = "5312536423851630001"


def topic_name(user: dict, user_id: int) -> str:
    username = str(user.get("username") or "").strip().lstrip("@")
    if username and re.fullmatch(r"[A-Za-z0-9_]{1,32}", username):
        return f"@{username}"
    first = str(user.get("first_name") or "").strip()
    last = str(user.get("last_name") or "").strip()
    parts = [part for part in (first, last) if part]
    if parts:
        return " ".join(parts)[:TOPIC_NAME_LIMIT]
    return f"user_{user_id}"


def topic_title(user: dict, user_id: int) -> str:
    return topic_name(user, user_id)[:TOPIC_NAME_LIMIT]


def topic_icon(mark: str | None) -> str | None:
    if mark == MARK_PROBLEM:
        return SUPPORT_ICON
    if mark == MARK_SUGGESTION:
        return IDEA_ICON
    return None


def action_mark(*, problem: bool, suggestion: bool) -> str | None:
    if problem:
        return MARK_PROBLEM
    if suggestion:
        return MARK_SUGGESTION
    return None


def fallback_mark(
    *,
    topic_mark: str | None,
    reported_problem: bool,
    sent_suggestion: bool,
) -> str | None:
    if topic_mark in (MARK_PROBLEM, MARK_SUGGESTION):
        return topic_mark
    if reported_problem:
        return MARK_PROBLEM
    if sent_suggestion:
        return MARK_SUGGESTION
    return None
