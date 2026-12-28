import unittest

from manager_bot.keyboards import stats_cancel_keyboard, stats_menu_keyboard


class StatsKeyboardTests(unittest.TestCase):
    def test_callback_data_within_telegram_limit(self) -> None:
        for markup in (stats_menu_keyboard(), stats_cancel_keyboard()):
            for row in markup.inline_keyboard:
                for button in row:
                    data = button.callback_data or ""
                    self.assertLessEqual(len(data.encode("utf-8")), 64, data)


if __name__ == "__main__":
    unittest.main()