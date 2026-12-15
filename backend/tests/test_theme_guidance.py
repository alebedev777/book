import unittest

from app.story.brief import _theme_guidance


class ThemeGuidanceTests(unittest.TestCase):
    def test_specific_guidance_is_not_shared_between_topics(self):
        self.assertIn("страх", _theme_guidance("fear").lower())
        self.assertIn("утрат", _theme_guidance("death").lower())
        self.assertNotIn("страх", _theme_guidance("things").lower())
        self.assertEqual(_theme_guidance(None), "")
        self.assertEqual(_theme_guidance("unknown"), "")
