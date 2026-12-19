import importlib
import json
import unittest
from collections import Counter
from copy import deepcopy
from unittest.mock import patch

from app.catalog import format_class_brief, get_class
from app.config import get_settings
from app.prompts import capture_prompts, compile_chat, remote_prompt_name
from app.story import StoryQualityError, generate_story
from app.story.brief import _purpose_block, _theme_blocks, _word_budget
from app.story.checks import _normalize_review
from app.story.models import _Concepts, _Selection, _Situation, _Spine
from app.story.shape import _ensure_situation, _ensure_spine, _select_concept
from story_fixtures import CONCEPTS, PROSE, SELECTION, SITUATION, SPINE, review

generation = importlib.import_module("app.story.generate")


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.responses = {}
        self.settings = get_settings().model_copy(
            update={
                "story_max_attempts": 2,
                "moderate_story_text": False,
            }
        )
        self.patchers = [
            patch.object(generation, "get_settings", return_value=self.settings),
            patch("app.story.steps.complete_json", side_effect=self.complete),
            patch("app.prompts.configure_langfuse", return_value=False),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def complete(self, name, *, temperature, **variables):
        self.calls.append((name, deepcopy(variables)))
        messages, _ = compile_chat(name, **variables)
        self.assertNotIn("{{", json.dumps(messages, ensure_ascii=False))
        queued = self.responses.get(name, [])
        if queued:
            return deepcopy(queued.pop(0))
        defaults = {
            "brief_check": {"ok": True, "reason": "Факты сохранены"},
            "concepts": CONCEPTS,
            "concept_review": SELECTION,
            "situation": SITUATION,
            "spine": SPINE,
            "prose": PROSE,
            "rewrite": PROSE,
            "review": review(),
        }
        return deepcopy(defaults[name])

    def generate(self, **overrides):
        args = {
            "child_name": "Маша",
            "child_age": 7,
            "learning_goal": "Страх",
            "theme_id": "fear",
            "page_count": 4,
            "problem": "Боится лифта.",
        }
        return generate_story(**{**args, **overrides})

    def counts(self):
        return Counter(name for name, _ in self.calls)

    def test_accepts_only_reviewed_story_and_records_prompt_versions(self):
        result = self.generate()
        self.assertTrue(result.review["final"]["ok"])
        self.assertEqual(self.counts()["review"], 1)
        self.assertEqual(result.review["attempts"][0]["selected"]["id"], 2)
        self.assertEqual(
            result.book.pages[0].setting, "Площадка: Blue walls, grey lift doors"
        )
        self.assertEqual(result.book.pages[0].props, "A red folded paper envelope")
        self.assertEqual(result.book.pages[-1].props, "")
        self.assertEqual(result.review["prompt_version"], "v9")
        self.assertEqual(len(result.review["prompts"]), 7)
        self.assertTrue(
            all(
                item["name"].startswith("book/v9/") for item in result.review["prompts"]
            )
        )
        self.assertTrue(
            all(len(item["sha256"]) == 64 for item in result.review["prompts"])
        )

    def test_missing_editor_cannot_pass_as_a_positive_review(self):
        for key in ("child_editor", "sequence_editor", "meaning_editor"):
            verdict = review()
            del verdict[key]
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, "review_schema"):
                _normalize_review(verdict, 4)

    def test_sequence_failure_triggers_replanning_before_acceptance(self):
        verdict = review()
        verdict["sequence_editor"]["continuity"] = {"ok": False, "reason": "Pages 2 and 3 conflict"}
        self.responses["review"] = [verdict, review()]
        result = self.generate()
        self.assertEqual(self.counts()["spine"], 2)
        self.assertEqual(result.review["attempts"][0]["final"]["repair"], "plan")

    def test_new_spine_cannot_silently_change_assigned_moves(self):
        situation = _Situation.model_validate(SITUATION)
        situation.moves.pop()
        spine = _Spine.model_validate(SPINE)
        spine.pages[-1].move = 3
        with self.assertRaisesRegex(RuntimeError, "распределение"):
            _ensure_spine(spine, 4, situation, [1, 1, 2, 3])
        _ensure_spine(spine, 4, situation, [1, 2, 3, 3])

    def test_every_editorial_step_receives_request_without_photo_description(self):
        self.responses["review"] = [review("prose"), review()]
        self.generate()
        for name, variables in self.calls:
            with self.subTest(stage=name):
                self.assertIn("Боится лифта", variables["client_block"])
                self.assertNotIn("character_bible", variables)
                if name == "brief_check":
                    self.assertEqual(set(variables), {"client_block", "narrative_block", "prose_json"})
                    continue
                self.assertIn("Реалистическая", variables["register_block"])

    def test_profile_is_context_not_evidence_and_card_alone_gets_independent_review(self):
        context = {"profile": {"interests": ["кометы"], "avoid": ["пауки"]}}
        self.generate(child_context=context)
        self.assertEqual(self.calls[0][1]["parent_request"], "Боится лифта.")
        self.assertIn("кометы", self.calls[0][1]["client_block"])
        self.assertIn("пауки", self.calls[-1][1]["client_block"])
        self.generate(problem="", theme_id="treasure-hunt")
        name, variables = self.calls[-1]
        self.assertEqual(name, "brief_check")
        self.assertIn("карту", variables["narrative_block"])

    def test_ordinary_theme_does_not_inject_a_prescribed_teaching_script(self):
        self.generate()
        goal = get_class("fear")[1].learning_goal
        for name, variables in self.calls:
            with self.subTest(stage=name):
                if name == "brief_check":
                    self.assertNotIn("meaning_block", variables)
                    continue
                self.assertNotIn(goal, variables["meaning_block"])
                self.assertNotIn(goal, variables["narrative_block"])
                self.assertNotIn("Герой называет страх", variables["narrative_block"])
                self.assertIn("Страх не побеждён навсегда", variables["narrative_block"])

    def test_supportive_theme_preserves_required_fact_and_speech(self):
        brief = format_class_brief("death", who="pet", scene="literal")
        self.assertIn("Смысл бережной истории", brief)
        self.assertIn("Один раз говорят «умер»", brief)
        self.assertIn("Питомец", brief)

    def test_incident_is_not_replaced_by_a_catalog_example(self):
        for theme in ("move", "friend-left", "kindergarten"):
            item = get_class(theme)[1]
            blocks = _theme_blocks(theme, "", "Планируем перемены", "", "", 5)
            self.assertNotIn(item.floor, " ".join(blocks))
            self.assertIn(item.floor, _theme_blocks(theme, "", "", "", "", 5)[0])
        for theme, who in (("death", "pet"), ("friend-surprise", "")):
            expected = format_class_brief(theme, who=who, child_age=5)
            self.assertIn(expected, _theme_blocks(theme, "", "Деталь", who, "", 5)[0])

    def test_prose_defect_rewrites_without_replanning(self):
        self.responses["review"] = [review("prose"), review()]
        result = self.generate()
        self.assertTrue(result.review["rewritten"])
        self.assertEqual(self.counts()["situation"], 1)
        self.assertEqual(self.counts()["rewrite"], 1)
        self.assertEqual(self.counts()["review"], 2)

    def test_plot_defect_replans_same_concept_without_cosmetic_rewrite(self):
        self.responses["review"] = [review("plan", "causality"), review()]
        self.generate()
        self.assertEqual(self.counts()["situation"], 2)
        self.assertEqual(self.counts()["concepts"], 1)
        self.assertEqual(self.counts()["rewrite"], 0)
        replans = [variables for name, variables in self.calls if name == "situation"]
        self.assertIn("A specific defect", replans[1]["feedback_json"])

    def test_uninteresting_concept_is_replaced(self):
        self.responses["review"] = [review("concept", "interest"), review()]
        self.generate()
        self.assertEqual(self.counts()["concepts"], 2)
        self.assertEqual(self.counts()["concept_review"], 2)
        self.assertEqual(self.counts()["rewrite"], 0)

    def test_exhausted_budget_never_returns_rejected_book(self):
        self.responses["review"] = [review("prose")] * 4
        with self.assertRaises(StoryQualityError) as raised:
            self.generate()
        self.assertFalse(raised.exception.audit["final"]["ok"])
        self.assertEqual(len(raised.exception.audit["attempts"]), 2)
        self.assertEqual(self.counts()["review"], 4)
        self.assertEqual(self.counts()["rewrite"], 2)
        self.assertTrue(raised.exception.audit["prompts"])

    def test_all_concepts_rejected_does_not_write_prose(self):
        rejected = deepcopy(SELECTION)
        rejected["selected_id"] = None
        for item in rejected["candidates"]:
            item["ok"] = False
        self.responses["concept_review"] = [rejected, rejected]
        with self.assertRaises(StoryQualityError):
            self.generate()
        self.assertEqual(self.counts()["prose"], 0)
        self.assertEqual(self.counts()["situation"], 0)

    def test_short_pages_are_not_padded_to_a_word_floor(self):
        prose = deepcopy(PROSE)
        for n, page in enumerate(prose["pages"]):
            page["text"] = ["Лифт.", "Маша отступила.", "Вместе!", "Вот он."][n]
        self.responses["prose"] = [prose]
        self.assertTrue(self.generate().review["final"]["ok"])
        self.assertEqual(self.counts()["rewrite"], 0)

    def test_bed_is_not_flagged_as_blood(self):
        prose = deepcopy(PROSE)
        prose["pages"][0]["text"] += " Гул echo по лестнице."
        self.responses["prose"] = [prose]
        result = self.generate()
        self.assertIn("echo", result.review["draft"]["pages"][0]["code"][0])
        self.assertEqual(self.counts()["rewrite"], 1)

    def test_bed_word_is_accepted(self):
        prose = deepcopy(PROSE)
        prose["pages"][0]["text"] = "Кровать стояла возле окна."
        self.responses["prose"] = [prose]
        self.assertTrue(self.generate().review["final"]["ok"])

    def test_mixed_alphabet_word_requires_prose_repair(self):
        prose = deepcopy(PROSE)
        prose["pages"][0]["text"] += " Тuk!"
        self.responses["prose"] = [prose]
        self.assertTrue(self.generate().review["rewritten"])
        self.assertEqual(self.counts()["rewrite"], 1)

    def test_invented_fact_evidence_requires_revision(self):
        self.responses["brief_check"] = [{"ok": False, "reason": "Страх зеркала подменил страх лифта"}]
        result = self.generate()
        self.assertEqual(result.review["draft"]["repair"], "concept")
        self.assertEqual(self.counts()["concepts"], 2)

    def test_paraphrase_is_decided_by_semantic_editor(self):
        prose = deepcopy(PROSE)
        prose["pages"][1]["text"] = "Двери кабины разошлись. Маша отступила."
        self.responses["prose"] = [prose]
        result = self.generate()
        self.assertTrue(result.review["draft"]["brief_check"]["ok"])
        self.assertEqual(self.counts()["concepts"], 1)

    def test_dialogue_line_break_is_restored_in_evidence_without_rewriting(self):
        prose = deepcopy(PROSE)
        prose["pages"][1]["text"] = "Маша отступила.\n— Подожди!"
        verdict = review()
        verdict["facts"][0]["quote"] = "Маша отступила. — Подожди!"
        self.responses["prose"] = [prose]
        self.responses["review"] = [verdict]
        result = self.generate()
        self.assertEqual(self.counts()["review"], 1)
        self.assertEqual(result.review["final"]["facts"][0]["quote"], prose["pages"][1]["text"])

    def test_missing_verbatim_quote_requires_revision(self):
        verdict = review()
        verdict["facts"][0]["quote"] = "несуществующая цитата"
        self.responses["review"] = [verdict, verdict]
        self.assertFalse(self.generate().review["draft"]["ok"])

    def test_nonadjacent_page_copy_requires_replanning(self):
        prose = deepcopy(PROSE)
        prose["pages"][3]["text"] = prose["pages"][0]["text"]
        self.responses["prose"] = [prose]
        self.assertEqual(self.generate().review["draft"]["repair"], "plan")

    def test_word_overflow_overrules_positive_llm_verdict(self):
        prose = deepcopy(PROSE)
        prose["pages"][0]["text"] = "слово " * 100
        self.responses["prose"] = [prose]
        result = self.generate()
        self.assertTrue(result.review["rewritten"])
        self.assertFalse(result.review["draft"]["ok"])
        self.assertIn("максимум 90", result.review["draft"]["pages"][0]["code"][0])

    def test_exact_repeated_pages_trigger_replanning(self):
        prose = deepcopy(PROSE)
        prose["pages"][1]["text"] = prose["pages"][0]["text"]
        self.responses["prose"] = [prose]
        result = self.generate()
        self.assertEqual(result.review["draft"]["repair"], "plan")
        self.assertEqual(self.counts()["situation"], 2)

    def test_missing_review_criterion_fails_closed(self):
        bad = review()
        del bad["criteria"]["interest"]
        self.responses["review"] = [bad] * 4
        with self.assertRaises(StoryQualityError) as raised:
            self.generate()
        self.assertIn(
            "review_schema", raised.exception.audit["attempts"][-1]["contract_error"]
        )

    def test_incomplete_review_retries_reading_without_regenerating_story(self):
        self.responses["review"] = [{"ok": True}, review()]
        result = self.generate()
        self.assertTrue(result.review["final"]["ok"])
        self.assertEqual(self.counts()["review"], 2)
        self.assertEqual(self.counts()["prose"], 1)
        self.assertEqual(self.counts()["situation"], 1)

    def test_family_can_explicitly_request_a_story_about_clothing(self):
        request = "Боится лифта. Надо вернуть другу его шарф."
        self.generate(problem=request)
        for _, variables in self.calls:
            self.assertIn(request, variables["client_block"])
            self.assertNotIn("character_bible", variables)

    def test_invalid_plan_is_repaired_inside_the_editorial_budget(self):
        invalid = deepcopy(SPINE)
        invalid["pages"][0]["location_id"] = "missing"
        self.responses["spine"] = [invalid]
        result = self.generate()
        self.assertTrue(result.review["final"]["ok"])
        self.assertIn("contract_error", result.review["attempts"][0])
        self.assertEqual(self.counts()["concepts"], 1)
        self.assertEqual(self.counts()["prose"], 1)
        self.assertEqual(self.counts()["situation"], 2)
        replans = [variables for name, variables in self.calls if name == "spine"]
        self.assertIn("неизвестное место", replans[1]["feedback_json"])

    def test_explicit_fact_is_required_even_when_model_approves_its_omission(self):
        rewritten = deepcopy(PROSE)
        rewritten["pages"][0]["text"] = "Барсик умер. Маша держала пустую миску."
        self.responses["rewrite"] = [rewritten]
        result = self.generate(theme_id="death", who="pet", scene="literal")
        self.assertFalse(result.review["draft"]["ok"])
        self.assertIn("назван прямо", result.review["draft"]["whole_code"])
        self.assertTrue(result.review["final"]["ok"])

    def test_meaning_editor_gate_cannot_be_waived_by_child_editor(self):
        data = review()
        data["child_editor"] = deepcopy(data["criteria"])
        data["meaning_editor"] = {
            name: {"ok": True, "reason": "specific evidence"}
            for name in (
                "meaning_in_action",
                "emotional_safety",
                "parent_value",
                "age_fit",
                "conversation_potential",
            )
        }
        data["meaning_editor"]["meaning_in_action"] = {
            "ok": False,
            "reason": "The moral is only stated in the last sentence",
        }
        self.responses["review"] = [data, data]
        with self.assertRaises(StoryQualityError):
            self.generate()
        self.assertEqual(self.calls[-1][0], "review")
        self.assertEqual(
            self.calls[0][1].get("page_count"), 4
        )

    def test_meaning_editor_checks_safe_behavior_model(self):
        data = review()
        data["meaning_editor"] = {
            name: {"ok": True, "reason": "specific evidence"}
            for name in (
                "meaning_in_action",
                "emotional_safety",
                "parent_value",
                "age_fit",
                "conversation_potential",
            )
        }
        data["meaning_editor"]["emotional_safety"] = {
            "ok": False,
            "reason": "The child throws a toy toward a dog to make it stop barking",
        }
        normalized = _normalize_review(data, 4)
        self.assertFalse(normalized["ok"])
        self.assertEqual(normalized["repair"], "plan")

    def test_invalid_page_budget_fails_before_llm(self):
        for count in (0, 1, 11):
            with self.subTest(count=count), self.assertRaises(ValueError):
                self.generate(page_count=count)
        self.assertEqual(self.calls, [])


class ContractTests(unittest.TestCase):
    def test_false_string_is_not_truthy_approval(self):
        data = review()
        data["ok"] = "false"
        with self.assertRaisesRegex(RuntimeError, "review_schema"):
            _normalize_review(data, 4)

    def test_failed_criterion_overrules_overall_approval_and_prose_routing(self):
        data = review("prose", "interest")
        data["ok"] = True
        result = _normalize_review(data, 4)
        self.assertFalse(result["ok"])
        self.assertEqual(result["repair"], "plan")

    def test_duplicate_or_missing_page_verdict_is_rejected(self):
        for pages in ([1, 1, 3, 4], [1, 2, 3], [1, 2, 3, 5]):
            data = review()
            data["pages"] = [{"page": n, "ok": True} for n in pages]
            with self.subTest(pages=pages), self.assertRaises(RuntimeError):
                _normalize_review(data, 4)

    def test_cannot_choose_rejected_or_unknown_concept(self):
        concepts = _Concepts.model_validate(CONCEPTS)
        for selected_id in (2, 99):
            selection = deepcopy(SELECTION)
            selection["selected_id"] = selected_id
            selection["candidates"][1]["ok"] = False
            with self.subTest(selected=selected_id), self.assertRaises(RuntimeError):
                _select_concept(concepts, _Selection.model_validate(selection))

    def test_duplicate_concept_reviews_are_rejected(self):
        selection = deepcopy(SELECTION)
        selection["candidates"][1]["id"] = 1
        with self.assertRaises(RuntimeError):
            _select_concept(
                _Concepts.model_validate(CONCEPTS), _Selection.model_validate(selection)
            )

    def test_pause_must_not_start_another_move(self):
        spine = _Spine.model_validate(SPINE)
        spine.pause_page = 2
        with self.assertRaisesRegex(RuntimeError, "пауза начинает"):
            _ensure_spine(spine, 4, _Situation.model_validate(SITUATION))

    def test_four_moves_on_four_pages_do_not_require_pause(self):
        _ensure_spine(
            _Spine.model_validate(SPINE), 4, _Situation.model_validate(SITUATION)
        )

    def test_move_budget_is_feasible_and_reports_actual_page_limit(self):
        situation = _Situation.model_validate(SITUATION)
        with self.assertRaisesRegex(RuntimeError, "для 2 страниц нужно от 2 до 2"):
            _ensure_situation(situation, 2)
        situation.moves = situation.moves[:2]
        with self.assertRaisesRegex(RuntimeError, "для 10 страниц нужно от 5 до 10"):
            _ensure_situation(situation, 10)
        _ensure_situation(situation, 6)

    def test_unknown_world_objects_and_locations_are_rejected(self):
        for field in ("prop_ids", "location_id"):
            spine = _Spine.model_validate(SPINE)
            setattr(
                spine.pages[0], field, ["missing"] if field == "prop_ids" else "missing"
            )
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                _ensure_spine(spine, 4, _Situation.model_validate(SITUATION))

    def test_careful_topics_use_supportive_purpose(self):
        self.assertIn("Бережная", _purpose_block("death"))
        self.assertIn("Художественная", _purpose_block("fear"))

    def test_word_budget_depends_on_age(self):
        self.assertLess(_word_budget(4)[1], _word_budget(10)[1])

    def test_old_production_prompts_cannot_override_new_contract(self):
        self.assertEqual(remote_prompt_name("review"), "book/v9/review")
        self.assertEqual(remote_prompt_name("design"), "book/v9/design")
        self.assertEqual(remote_prompt_name("cast"), "book/v6/cast")
        self.assertEqual(remote_prompt_name("theme_chat"), "book/v2/theme_chat")

    def test_prompt_capture_resets_after_exception(self):
        with patch("app.prompts.configure_langfuse", return_value=False):
            with self.assertRaises(ValueError):
                with capture_prompts() as first:
                    compile_chat("concepts")
                    raise ValueError()
            with capture_prompts() as second:
                compile_chat("review")
            self.assertEqual(len(first), 1)
            self.assertEqual(len(second), 1)
            self.assertEqual(next(iter(second.values()))["name"], "book/v9/review")


if __name__ == "__main__":
    unittest.main()
