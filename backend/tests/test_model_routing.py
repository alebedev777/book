import unittest
from types import SimpleNamespace

from app.llm_json import model_for_prompt


class ModelRoutingTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(
            openai_chat_model="legacy-model",
            openai_creative_model="gemini-creative",
            openai_fast_model="deepseek/deepseek-v4-flash",
        )

    def test_creative_prompts_stay_on_quality_model(self):
        for name in ("concepts", "prose", "rewrite"):
            with self.subTest(name=name):
                self.assertEqual(model_for_prompt(name, self.settings), "gemini-creative")

    def test_short_structured_checks_use_fast_model(self):
        for name in (
            "concept_review",
            "situation",
            "spine",
            "review",
            "brief_check",
            "theme_chat",
        ):
            with self.subTest(name=name):
                self.assertEqual(
                    model_for_prompt(name, self.settings), "deepseek/deepseek-v4-flash"
                )

    def test_empty_split_preserves_legacy_single_model(self):
        settings = SimpleNamespace(
            openai_chat_model="legacy-model",
            openai_creative_model="",
            openai_fast_model="",
        )
        self.assertEqual(model_for_prompt("review", settings), "legacy-model")

