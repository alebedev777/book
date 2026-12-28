import unittest
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.handlers.menu import on_navigation, on_start
from bot.keyboards import ideas_intervals, invite_markup, navigation_keyboard
from bot.texts import (
    BALANCE,
    BOOKS,
    IDEAS,
    INVITE,
    OLD_BALANCE,
    balance_card,
    book_word,
    ideas_card,
    invite_text,
)


class BotMenuTests(unittest.TestCase):
    def test_balance_when_only_gift_available(self):
        user = SimpleNamespace(books_balance=0, video_balance=0, gift_available=True)
        store = dict(prices={}, subscriptions=[], singles=[], failed=[], video_enabled=False)
        text, markup = balance_card(user, store, {})
        self.assertIn("мини-книгу бесплатно", text)
        self.assertNotIn("0", text)
        self.assertNotIn("₽", text)
        self.assertEqual([row[0].text for row in markup.inline_keyboard], ["Создать мини-книгу"])

    def test_balance_lists_real_books_dates_and_relevant_actions(self):
        user = SimpleNamespace(books_balance=2, video_balance=3, gift_available=False,
                               free_after=datetime(2027, 1, 23, 16, tzinfo=UTC))
        store = dict(prices={}, singles=["b"], failed=[], video_enabled=True, subscriptions=[
            dict(hero="a", remaining=12, next_at=datetime(2027, 1, 4, 17, tzinfo=UTC),
                 zone="Europe/Moscow", send=False),
        ])
        settings = SimpleNamespace(suggestion_timezone="Europe/Moscow", mini_app_url="https://example.org/?v=1")
        with patch("bot.texts.get_settings", return_value=settings), patch("bot.keyboards.get_settings", return_value=settings):
            text, markup = balance_card(user, store, {"a": "Миша", "b": "Мира"})
        self.assertIn("23.01.2027 в 19:00", text)
        self.assertIn("Мира · большая книга оплачена", text)
        with patch("bot.texts.get_settings", return_value=settings), patch("bot.keyboards.get_settings", return_value=settings):
            packs, _ = balance_card(user, dict(store, book_counts={"b": 3}), {"b": "Мира"})
        self.assertIn("Мира · можно создать ещё 3 книги", packs)
        self.assertIn("Миша · осталось выпусков — 12", text)
        self.assertIn("в библиотеке 04.01 в 20:00", text)
        self.assertIn("создать ещё 2 книги", text)
        self.assertIn("озвучить ещё 3 книги", text)
        self.assertEqual([row[0].web_app.url for row in markup.inline_keyboard],
                         ["https://example.org/?v=1&shop=1", "https://example.org/?v=1&books=1"])

    def test_no_gift_never_offers_free_creation(self):
        user = SimpleNamespace(books_balance=0, video_balance=0, gift_available=False, free_after=None)
        store = dict(prices={}, subscriptions=[], singles=[], failed=[], video_enabled=False)
        text, markup = balance_card(user, store, {})
        self.assertIn("уже создаётся", text)
        self.assertEqual(markup.inline_keyboard[0][0].text, "Открыть мои книги")
        store["prices"] = {"single": 29900, "subscription": 299000}
        text, markup = balance_card(user, store, {})
        self.assertIn("299 ₽", text)
        self.assertIn("2990 ₽", text)
        self.assertIn("Деньги не спишутся", text)
        self.assertIn("shop=1", markup.inline_keyboard[0][0].web_app.url)

    def test_navigation_uses_persistent_reply_keyboard(self):
        keyboard = navigation_keyboard()
        self.assertTrue(keyboard.is_persistent)
        self.assertEqual(
            [[button.text for button in row] for row in keyboard.keyboard],
            [[BOOKS, BALANCE], [INVITE, IDEAS]],
        )
        self.assertTrue(all(button.web_app is None for row in keyboard.keyboard for button in row))

    def test_invite_explains_bonus_after_first_payment(self):
        with patch("bot.runtime.BOT_USERNAME", "book_bot"):
            user = SimpleNamespace(referral_code="abc")
            text = invite_text(user)
            markup = invite_markup(user)
        self.assertIn("<b>Пригласите друга</b>", text)
        self.assertIn("ещё не открывал этого бота", text)
        self.assertIn("<b>3 книги</b>", text)
        self.assertIn("<code>https://t.me/book_bot?start=ref_abc</code>", text)
        self.assertNotIn("мини-книг", text)
        self.assertEqual(markup.inline_keyboard[0][0].copy_text.text, "https://t.me/book_bot?start=ref_abc")

    def test_book_word(self):
        self.assertEqual([book_word(n) for n in (1, 3, 5, 11, 21)],
                         ["книгу", "книги", "книг", "книг", "книгу"])

    def test_interval_picker_offers_recurring_options_and_navigation(self):
        rows = ideas_intervals().inline_keyboard
        self.assertEqual([row[0].callback_data for row in rows[:-1]],
                         ["ideas:interval:1", "ideas:interval:3", "ideas:interval:7"])
        self.assertEqual(rows[-1][0].callback_data, "ideas:card")
        card, markup = ideas_card(True, date(2026, 12, 29), 14)
        self.assertIn("Раз в две недели", card)
        self.assertIn("29.12.2026", card)
        self.assertEqual(markup.inline_keyboard[-1][0].callback_data, "ideas:off")


class StartTests(unittest.IsolatedAsyncioTestCase):
    async def test_old_balance_keyboard_opens_updated_card(self):
        for label in (OLD_BALANCE, BALANCE):
            message = SimpleNamespace(text=label, from_user=object(), delete=AsyncMock())
            with patch("bot.handlers.menu.on_balance", new_callable=AsyncMock) as show:
                await on_navigation(message)
                show.assert_awaited_once_with(message)

    async def test_creation_stays_available_below_greeting(self):
        for gift, label in [(True, "Создать мини-книгу"), (False, "Создать книгу")]:
            message = SimpleNamespace(text="/start", from_user=object(), answer=AsyncMock())
            with patch("bot.handlers.menu.remember_user", return_value=SimpleNamespace(gift_available=gift)):
                await on_start(message)
            greeting, invitation = message.answer.await_args_list
            self.assertEqual(greeting.kwargs["reply_markup"], navigation_keyboard())
            button = invitation.kwargs["reply_markup"].inline_keyboard[0][0]
            self.assertEqual(button.text, label)
            self.assertIsNotNone(button.web_app)
            self.assertEqual("в подарок" in invitation.args[0], gift)
            self.assertEqual(greeting.kwargs["parse_mode"], "HTML")
            self.assertEqual(invitation.kwargs["parse_mode"], "HTML")
            self.assertIn("<b>", greeting.args[0])
