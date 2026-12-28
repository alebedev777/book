import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.generation.llm.llm_json import complete_json, model_for_prompt


class ModelRoutingTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(
            openai_chat_model="legacy-model",
            openai_creative_model="gemini-creative",
            openai_fast_model="deepseek/deepseek-v4-flash",
        )

    def test_creative_prompts_stay_on_quality_model(self):
        for name in ("concepts", "concept_review", "prose", "brief_check"):
            with self.subTest(name=name):
                self.assertEqual(model_for_prompt(name, self.settings), "gemini-creative")

    def test_short_structured_checks_use_fast_model(self):
        for name in (
            "situation",
            "spine",
            "review",
            "theme_chat",
        ):
            with self.subTest(name=name):
                self.assertEqual(
                    model_for_prompt(name, self.settings), "deepseek/deepseek-v4-flash"
                )

    @patch("app.generation.llm.llm_json.compile_chat", return_value=([], None))
    @patch("app.generation.llm.llm_json.get_openai_client")
    def test_story_timeout_does_not_trigger_sdk_retries(self, get_client, _compile):
        client = get_client.return_value
        create = client.with_options.return_value.chat.completions.create
        create.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            complete_json("prose", temperature=0.8)
        client.with_options.assert_called_once_with(max_retries=0)
        create.assert_called_once()

    def test_empty_split_preserves_legacy_single_model(self):
        settings = SimpleNamespace(
            openai_chat_model="legacy-model",
            openai_creative_model="",
            openai_fast_model="",
        )
        self.assertEqual(model_for_prompt("review", settings), "legacy-model")

