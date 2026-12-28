"""Все тексты, которые клиент видит в чате бота.

Кнопки, команды, карточки меню и уведомления о книге собраны здесь,
чтобы формулировки можно было править в одном месте.
Карточки уходят в Telegram с parse_mode=HTML: жирный заголовок, курсив для подсказки.
"""

from datetime import date
from html import escape
from zoneinfo import ZoneInfo

from app.commerce.billing import format_rub, referral_link
from app.config import get_settings
from app.idea_schedule import INTERVAL_LABELS
from app.models import User
from bot import runtime

PARSE_MODE = "HTML"

# --- Команды в меню Telegram ---

CMD_START = "start"
CMD_START_DESC = "Что умеет бот и с чего начать"
CMD_BALANCE = "balance"
CMD_BALANCE_DESC = "Подарок, книги, подписка и озвучка"
CMD_LINK = "link"
CMD_LINK_DESC = "Пригласить друга и получить книги"

# --- Нижнее меню ---

CREATE = "📖 Создать книгу"
BOOKS = "📚 Мои книги"
BALANCE = "💳 Баланс и тарифы"
OLD_BALANCE = "💳 Баланс"
INVITE = "🎁 Пригласить"
IDEAS = "💡 Идеи"
MENU = "🏠 Меню"

# --- Кнопки под сообщениями ---

BTN_CREATE_GIFT = "Создать мини-книгу"
BTN_CREATE_BOOK = "Создать книгу"
BTN_CREATE_FULL = "Создать большую книгу"
BTN_COPY_LINK = "Скопировать ссылку"
BTN_IDEAS_FREQ = "Изменить частоту"
BTN_IDEAS_ON = "Получать идеи"
BTN_IDEAS_OFF = "Отключить"
BTN_IDEAS_OFF_PUSH = "Отключить идеи"
BTN_BACK = "Назад"
BTN_BOOKS_PREV = "‹ Назад"
BTN_BOOKS_NEXT = "Дальше ›"
BTN_SHOP_SUB = "Управлять подпиской"
BTN_SHOP = "Книги и подписка"
BTN_SHOP_CREATE = "Создать большую книгу"
BTN_VIDEO_PICK = "Выбрать книги для озвучки"
BTN_BOOKS_OPEN = "Открыть мои книги"
BTN_OPEN_BOOK = "Открыть книгу"
BTN_OPEN_EDITOR = "Открыть редактор"
BTN_VIDEO = "▶️ Видео с озвучкой"
BTN_PRINT = "Обсудить печать"

# --- /start ---

START_GIFT = (
    "<b>Сказка, где главный герой — ваш ребёнок</b>\n\n"
    "Ребёнок открывает книгу и узнаёт себя на иллюстрациях. "
    "Вы выбираете тему, а бот собирает историю с картинками и присылает PDF в этот чат.\n\n"
    "<b>Что можно получить</b>\n"
    "• бесплатную мини-книгу на 4 страницы\n"
    "• большую книгу на 10 страниц и 2 панорамы\n"
    "• новую историю каждый вечер по подписке\n"
    "• видео с озвучкой и файл для печати"
)
START_RETURN = (
    "<b>С возвращением</b>\n\n"
    "Здесь можно открыть готовые книги, создать новую историю "
    "или проверить, что доступно на балансе."
)
START_GIFT_INVITE = (
    "<b>Первая мини-книга — в подарок</b>\n\n"
    "Добавьте имя, возраст и фото ребёнка. Затем выберите тему и стиль иллюстраций. "
    "Готовый PDF придёт сюда.\n\n"
    "<i>Нажмите кнопку ниже, чтобы начать.</i>"
)
START_RETURN_INVITE = (
    "<b>Новая книга</b>\n\n"
    "Можно придумать приключение перед сном или историю о том, что сейчас важно ребёнку. "
    "PDF придёт в этот чат.\n\n"
    "<i>Нажмите кнопку ниже, чтобы открыть редактор.</i>"
)

CREATE_GIFT_TITLE = (
    "<b>Подарочная мини-книга</b>\n\n"
    "Это короткая история на 4 страницы с иллюстрациями. "
    "Добавьте героя, выберите тему и стиль — PDF придёт в этот чат.\n\n"
    "<i>Нажмите кнопку ниже, чтобы начать.</i>"
)
CREATE_FULL_TITLE = (
    "<b>Новая книга</b>\n\n"
    "Выберите героя, тему и стиль. Готовый PDF придёт сюда и сохранится в «Моих книгах».\n\n"
    "<i>Нажмите кнопку ниже, чтобы открыть редактор.</i>"
)

# --- Мои книги ---

BOOKS_EMPTY = (
    "<b>Мои книги</b>\n\n"
    "Здесь появятся готовые PDF. Создайте первую книгу — она придёт в этот чат "
    "и останется в библиотеке.\n\n"
    "<i>Нажмите кнопку ниже, чтобы начать.</i>"
)
BOOKS_LIST = (
    "<b>Мои книги</b>\n"
    "Страница {page} из {pages}\n\n"
    "Нажмите на название — PDF придёт в этот чат."
)
BOOK_NOT_FOUND = "Книга не найдена"
BOOK_UNAVAILABLE = "Книга недоступна"
BOOK_SEND_FAILED = "Не удалось отправить книгу. Попробуйте ещё раз."
BOOK_SENT = "Книга отправлена в чат"

# --- Озвучка ---

VIDEO_UNAVAILABLE = "Озвучка сейчас недоступна"
VIDEO_CONFIRM_IN_APP = "Подтвердите выбор книги в приложении"
VIDEO_PAY_NOTE = (
    "<b>Видео с озвучкой</b>\n\n"
    "Видео оплачивается отдельно. Если ролик уже готов, повторная отправка бесплатна.\n\n"
    "<i>Откройте книгу и подтвердите выбор.</i>"
)
VIDEO_PREPARING = (
    "<b>Готовлю видео с озвучкой</b>\n\n"
    "Чат можно закрыть. Ролик придёт сюда, когда будет готов."
)
VIDEO_FAILED = (
    "<b>Не удалось прислать видео</b>\n\n"
    "Попробуйте ещё раз: нажмите кнопку под PDF книги."
)

# --- Идеи ---

IDEAS_ON = "<b>Идеи включены</b>"
IDEAS_NEXT = "Следующая идея — <b>{date}</b>."
IDEAS_FREQ_HINT = "<i>Частоту можно изменить в любой момент.</i>"
IDEAS_OFF_TITLE = "<b>Идеи для книг</b>"
IDEAS_OFF_LEAD = (
    "Иногда трудно понять, о чём почитать сегодня. "
    "Бот бесплатно пришлёт короткую тему и вопрос, который можно задать ребёнку."
)
IDEAS_OFF_SAMPLE = (
    "<i>Лисёнок взял на прогулку два мелка, "
    "но стеснялся позвать кого-нибудь рисовать.</i>"
)
IDEAS_OFF_QUESTION = "Спросите ребёнка: «Как лисёнку начать разговор?»"
IDEAS_OFF_PITCH = "Отключить рассылку можно в любой момент."
IDEAS_FREQ_PROMPT = (
    "<b>Как часто присылать идеи?</b>\n\n"
    "Если выберете «Каждый день», первая идея придёт завтра."
)
IDEAS_INTERVAL_UNAVAILABLE = "Интервал недоступен"
IDEAS_NEED_MENU = "Сначала откройте меню"
IDEAS_ENABLED_TOAST = "Рассылка включена"
IDEAS_DISABLED_TOAST = "Рассылка отключена"
IDEA_PUSH_TITLE = "<b>Идея для книги</b>"
IDEA_PUSH_HINT = "<i>Можно сразу открыть редактор и сделать по этой теме книгу.</i>"

# --- Приглашение ---

INVITE_TITLE = "<b>Пригласите друга</b>"
INVITE_LEAD = (
    "Отправьте ссылку родителю, который ещё не открывал этого бота. "
    "Друг сможет сделать свою книгу, а вы получите бонус."
)
INVITE_BODY = "После его первой оплаты на ваш баланс придёт <b>{books}</b>."
INVITE_RULES = (
    "<i>Тестовые покупки не учитываются. "
    "Засчитывается только первая реальная оплата друга.</i>"
)
INVITE_COPY_HINT = "Ссылку можно скопировать кнопкой ниже или нажатием на неё:"
INVITE_CODE_FALLBACK = "Код приглашения: <code>{code}</code>"

# --- Баланс ---

BALANCE_TITLE = "<b>Баланс и тарифы</b>"
BALANCE_LEAD = "Здесь видно, что можно создать сейчас, и какие тарифы доступны."
BALANCE_NOW = "<b>Сейчас</b>"
BALANCE_GIFT = "🎁 Можно создать мини-книгу бесплатно."
BALANCE_GIFT_HINT = "Выберите тему и стиль. Пришлём в чат 4 страницы с иллюстрациями."
BALANCE_NEXT_GIFT = "🎁 Следующая бесплатная мини-книга — <b>{when}</b> ({tz})."
BALANCE_GIFT_BUSY = "⏳ Мини-книга уже создаётся. Пришлём PDF в этот чат."
BALANCE_BOOKS_LEFT = "📖 С баланса можно создать ещё {count} {word}."
BALANCE_HERO_FALLBACK = "Герой"
BALANCE_PAID = "<b>Оплаченные книги</b>"
BALANCE_SINGLE_READY = "большая книга оплачена. Осталось выбрать тему."
BALANCE_SINGLE_LEFT = "можно создать ещё {count} {word}."
BALANCE_SUB = "<b>Подписка</b>"
BALANCE_SUB_ACTIVE = "📅 {name} · осталось выпусков — {remaining}. Следующий {where} {when}."
BALANCE_SUB_SETUP = "📅 {name} · подписка оплачена. Завершите настройку для первого выпуска."
BALANCE_SEND_CHAT = "в чате"
BALANCE_SEND_LIBRARY = "в библиотеке"
BALANCE_VIDEO = "<b>Озвучка</b>"
BALANCE_VIDEO_LEFT = "🎬 Можно озвучить ещё {count} {word}."
BALANCE_OFFERS = "<b>Тарифы</b>"
BALANCE_OFFER_SINGLE = "Большая книга · {price} за 10 страниц и 2 панорамы"
BALANCE_OFFER_SUB = "По книге каждый день · {price} за 30 выпусков"
BALANCE_TEST_MODE = "<i>Тестовый режим. Деньги не спишутся.</i>"

# --- Поддержка и выдача книги ---

SUPPORT_STUB = (
    "<b>Поддержка</b>\n\n"
    "Напишите, чем можем помочь. Ответ придёт в этот чат."
)
WEBAPP_THANKS = (
    "<b>Книга уже собирается</b>\n\n"
    "Когда PDF будет готов, он придёт в этот чат. Можно закрыть приложение."
)
BOOK_ADULT_HEADING = "<b>Для взрослого</b>"
BOOK_ADULT_EMPTY = "—"
GIFT_READY_CAPTION = (
    "<b>Подарочная мини-книга готова</b>\n"
    "Если захотите продолжить, можно сделать большую книгу и глубже раскрыть выбранную тему.\n\n"
)
BOOK_FAIL_GIFT = (
    "<b>Не удалось создать мини-книгу</b>\n\n"
    "Подарок снова доступен, можно попробовать ещё раз."
)
BOOK_FAIL_SUB = (
    "<b>Не удалось создать выпуск</b>\n\n"
    "Повторите его в разделе подписки."
)
BOOK_FAIL_PAID = (
    "<b>Не удалось создать книгу</b>\n\n"
    "Можно попробовать ещё раз без повторной покупки."
)
PRINT_PDF_TITLE = "{title} · печать"
PRINT_PDF_NOTE = (
    "Печать на A4 с двух сторон, переворот по длинному краю. "
    "Перед тиражом проверьте поля и сгиб на пробном экземпляре."
)


def h(value: object) -> str:
    return escape(str(value), quote=False)


def start_greeting(*, gift_available: bool) -> str:
    return START_GIFT if gift_available else START_RETURN


def start_invitation(*, gift_available: bool) -> str:
    return START_GIFT_INVITE if gift_available else START_RETURN_INVITE


def create_title(*, gift_available: bool) -> str:
    return CREATE_GIFT_TITLE if gift_available else CREATE_FULL_TITLE


def create_button_label(*, gift_available: bool) -> str:
    return BTN_CREATE_GIFT if gift_available else BTN_CREATE_BOOK


def books_list_text(page: int, pages: int) -> str:
    return BOOKS_LIST.format(page=page, pages=pages)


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


def book_word(count: int) -> str:
    if 11 <= count % 100 <= 14:
        return "книг"
    return {1: "книгу", 2: "книги", 3: "книги", 4: "книги"}.get(count % 10, "книг")


def link_for(user: User) -> str:
    link = referral_link(user.referral_code, runtime.BOT_USERNAME)
    if link:
        return link
    return INVITE_CODE_FALLBACK.format(code=h(user.referral_code))


def invite_text(user: User) -> str:
    bonus = get_settings().referral_bonus_books
    books = f"{bonus} {book_word(bonus)}"
    link = link_for(user)
    link_line = f"<code>{h(link)}</code>" if link.startswith("https://") else link
    return (
        f"{INVITE_TITLE}\n\n"
        f"{INVITE_LEAD}\n\n"
        f"{INVITE_BODY.format(books=books)}\n\n"
        f"{INVITE_RULES}\n\n"
        f"{INVITE_COPY_HINT}\n"
        f"{link_line}"
    )


def ideas_text(enabled: bool, scheduled: date | None = None, interval: int | None = None) -> str:
    if enabled:
        lines = [IDEAS_ON, ""]
        if interval in INTERVAL_LABELS:
            lines.append(f"Частота: <b>{INTERVAL_LABELS[interval]}</b>")
        if scheduled:
            lines.append(IDEAS_NEXT.format(date=f"{scheduled:%d.%m.%Y}"))
        lines.extend(["", IDEAS_FREQ_HINT])
        return "\n".join(lines)
    return (
        f"{IDEAS_OFF_TITLE}\n\n"
        f"{IDEAS_OFF_LEAD}\n\n"
        f"{IDEAS_OFF_SAMPLE}\n\n"
        f"{IDEAS_OFF_QUESTION}\n\n"
        f"{IDEAS_OFF_PITCH}"
    )


def ideas_card(enabled: bool, scheduled: date | None = None, interval: int | None = None):
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    text = ideas_text(enabled, scheduled, interval)
    label = BTN_IDEAS_FREQ if enabled else BTN_IDEAS_ON
    rows = [[InlineKeyboardButton(text=label, callback_data="ideas:intervals")]]
    if enabled:
        rows.append([InlineKeyboardButton(text=BTN_IDEAS_OFF, callback_data="ideas:off")])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


def balance_text(user: User, store: dict, names: dict) -> str:
    lines = [BALANCE_TITLE, "", BALANCE_LEAD, "", BALANCE_NOW]
    if user.gift_available:
        lines.extend([BALANCE_GIFT, BALANCE_GIFT_HINT])
    elif user.free_after:
        when = user.free_after.astimezone(ZoneInfo(get_settings().suggestion_timezone))
        lines.append(BALANCE_NEXT_GIFT.format(when=f"{when:%d.%m.%Y в %H:%M}", tz=when.tzname()))
    else:
        lines.append(BALANCE_GIFT_BUSY)

    if user.books_balance:
        lines.append(BALANCE_BOOKS_LEFT.format(count=user.books_balance, word=book_word(user.books_balance)))

    paid = []
    for hero in store["singles"]:
        count = store.get("book_counts", {}).get(str(hero), 1)
        status = (
            BALANCE_SINGLE_READY if count == 1
            else BALANCE_SINGLE_LEFT.format(count=count, word=book_word(count))
        )
        paid.append(f"📖 {h(names.get(str(hero), BALANCE_HERO_FALLBACK))} · {status}")
    if paid:
        lines.extend(["", BALANCE_PAID, *paid])

    subs = []
    for period in store["subscriptions"]:
        name = h(names.get(str(period["hero"]), BALANCE_HERO_FALLBACK))
        if period["next_at"]:
            when = period["next_at"].astimezone(ZoneInfo(period["zone"]))
            where = BALANCE_SEND_CHAT if period["send"] else BALANCE_SEND_LIBRARY
            subs.append(BALANCE_SUB_ACTIVE.format(
                name=name, remaining=period["remaining"], where=where, when=f"{when:%d.%m в %H:%M}",
            ))
        else:
            subs.append(BALANCE_SUB_SETUP.format(name=name))
    if subs:
        lines.extend(["", BALANCE_SUB, *subs])

    if user.video_balance:
        lines.extend(["", BALANCE_VIDEO, BALANCE_VIDEO_LEFT.format(
            count=user.video_balance, word=book_word(user.video_balance),
        )])

    prices = store["prices"]
    offers = []
    if "single" in prices:
        offers.append(BALANCE_OFFER_SINGLE.format(price=format_rub(prices["single"])))
    if "subscription" in prices and not store["subscriptions"]:
        offers.append(BALANCE_OFFER_SUB.format(price=format_rub(prices["subscription"])))
    if offers:
        lines.extend(["", BALANCE_OFFERS, *offers, "", BALANCE_TEST_MODE])
    return "\n".join(lines)


def balance_card(user: User, store: dict, names: dict):
    from bot.keyboards import app_button, create_button
    from aiogram.types import InlineKeyboardMarkup

    rows = []
    if user.gift_available:
        rows.append([create_button(user)])

    prices = store["prices"]
    offers = "single" in prices or ("subscription" in prices and not store["subscriptions"])
    if store["subscriptions"] or store["singles"] or store["failed"] or offers or user.books_balance:
        label = BTN_SHOP_SUB if store["subscriptions"] else BTN_SHOP
        if not store["subscriptions"] and (store["singles"] or user.books_balance):
            label = BTN_SHOP_CREATE
        rows.append([app_button(label, "shop")])
    if user.video_balance and store["video_enabled"]:
        rows.append([app_button(BTN_VIDEO_PICK, "books")])
    elif not rows:
        rows.append([app_button(BTN_BOOKS_OPEN, "books")])
    return balance_text(user, store, names), InlineKeyboardMarkup(inline_keyboard=rows)
