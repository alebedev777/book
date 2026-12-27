from datetime import date
from zoneinfo import ZoneInfo

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.billing import format_rub, referral_link
from app.config import get_settings
from app.idea_schedule import INTERVAL_LABELS
from app.models import User
from bot import runtime
from bot.keyboards import app_button, create_button


def book_word(count: int) -> str:
    if 11 <= count % 100 <= 14:
        return "книг"
    return {1: "книгу", 2: "книги", 3: "книги", 4: "книги"}.get(count % 10, "книг")


def link_for(user: User) -> str:
    link = referral_link(user.referral_code, runtime.BOT_USERNAME)
    if link:
        return link
    return f"Код приглашения: {user.referral_code}"


def invite_text(user: User) -> str:
    bonus = get_settings().referral_bonus_books
    books = f"{bonus} {book_word(bonus)}"
    link = link_for(user)
    link_line = f"`{link}`" if link.startswith("https://") else link
    return (
        "*Пригласите друга*\n\n"
        "Отправьте ссылку другу, который ещё не открывал бота. "
        f"Тестовые покупки не учитываются. После его первой реальной оплаты на ваш баланс придёт *{books}*.\n\n"
        "Нажмите на ссылку, чтобы скопировать:\n\n"
        f"{link_line}"
    )


def ideas_card(enabled: bool, scheduled: date | None = None, interval: int | None = None) -> tuple[str, InlineKeyboardMarkup]:
    if enabled:
        text = "💡 Идеи для книг включены"
        if interval in INTERVAL_LABELS:
            text += f"\n{INTERVAL_LABELS[interval]}"
        if scheduled:
            text += f"\nСледующая идея — {scheduled:%d.%m.%Y}."
        text += "\n\nЧастоту можно изменить в любой момент."
    else:
        text = (
            "💡 О чём почитать вместе?\n\n"
            "Лисёнок взял на прогулку два мелка, "
            "но стеснялся позвать кого-нибудь рисовать.\n\n"
            "Спросите ребёнка: «Как лисёнку начать разговор?»\n\n"
            "Будем бесплатно присылать сюда темы для книг и подсказывать, о чём поговорить с ребёнком. "
            "Отключить можно в любой момент."
        )
    label = "Изменить частоту" if enabled else "Получать идеи"
    rows = [[InlineKeyboardButton(text=label, callback_data="ideas:intervals")]]
    if enabled:
        rows.append([InlineKeyboardButton(text="Отключить", callback_data="ideas:off")])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


def balance_card(user: User, store: dict, names: dict) -> tuple[str, InlineKeyboardMarkup]:
    rows = []
    if user.gift_available:
        lines = ["🎁 Можно создать мини-книгу бесплатно.",
                 "Выберите тему и стиль. Пришлём в чат 4 страницы с иллюстрациями."]
        rows.append([create_button(user)])
    elif user.free_after:
        when = user.free_after.astimezone(ZoneInfo(get_settings().suggestion_timezone))
        lines = [f"🎁 Следующая бесплатная мини-книга — {when:%d.%m.%Y в %H:%M} ({when.tzname()})."]
    else:
        lines = ["⏳ Мини-книга уже создаётся. Пришлём PDF в этот чат."]

    if user.books_balance:
        lines.append(f"📖 С баланса можно создать ещё {user.books_balance} {book_word(user.books_balance)}.")
    for hero in store["singles"]:
        count = store.get("book_counts", {}).get(str(hero), 1)
        status = "большая книга оплачена. Осталось выбрать тему." if count == 1 else f"можно создать ещё {count} {book_word(count)}."
        lines.append(f"📖 {names.get(str(hero), 'Герой')} · {status}")
    for period in store["subscriptions"]:
        name = names.get(str(period["hero"]), "Герой")
        if period["next_at"]:
            when = period["next_at"].astimezone(ZoneInfo(period["zone"]))
            where = "в чате" if period["send"] else "в библиотеке"
            lines.append(f"📅 {name} · осталось выпусков — {period['remaining']}. "
                         f"Следующий {where} {when:%d.%m в %H:%M}.")
        else:
            lines.append(f"📅 {name} · подписка оплачена. Завершите настройку для первого выпуска.")
    if user.video_balance:
        lines.append(f"🎬 Можно озвучить ещё {user.video_balance} {book_word(user.video_balance)}.")

    prices = store["prices"]
    offers = []
    if "single" in prices:
        offers.append(f"Большая книга · {format_rub(prices['single'])} за 10 страниц и 2 панорамы")
    if "subscription" in prices and not store["subscriptions"]:
        offers.append(f"По книге каждый день · {format_rub(prices['subscription'])} за 30 выпусков")
    if offers:
        lines.extend(["", *offers, "Тестовый режим. Деньги не спишутся."])
    if store["subscriptions"] or store["singles"] or store["failed"] or offers or user.books_balance:
        label = "Управлять подпиской" if store["subscriptions"] else "Книги и подписка"
        if not store["subscriptions"] and (store["singles"] or user.books_balance):
            label = "Создать большую книгу"
        rows.append([app_button(label, "shop")])
    if user.video_balance and store["video_enabled"]:
        rows.append([app_button("Выбрать книги для озвучки", "books")])
    elif not rows:
        rows.append([app_button("Открыть мои книги", "books")])
    return "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=rows)
