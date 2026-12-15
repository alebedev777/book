import unittest

from bot.main import BALANCE, BOOKS, CREATE, INVITE, MENU, navigation_keyboard


class BotMenuTests(unittest.TestCase):
    def test_navigation_uses_persistent_reply_keyboard(self):
        keyboard = navigation_keyboard()
        self.assertTrue(keyboard.is_persistent)
        self.assertEqual(
            [[button.text for button in row] for row in keyboard.keyboard],
            [[CREATE, BOOKS], [BALANCE, INVITE], [MENU]],
        )
        self.assertTrue(all(button.web_app is None for row in keyboard.keyboard for button in row))
