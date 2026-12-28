import importlib
import json
import unittest
from collections import Counter
from copy import deepcopy
from unittest.mock import patch

from app.catalog import format_class_brief, get_class
from app.config import get_settings
from app.generation.llm.prompts import capture_prompts, compile_chat, remote_prompt_name
from app.story import StoryQualityError, generate_story
from app.story.brief import _purpose_block, _theme_blocks, _word_budget
from app.story.checks import _normalize_review
from app.story.models import _Concepts, _Selection, _Situation, _Spine
from app.story.shape import _ensure_situation, _ensure_spine, _rank_concepts
from story.story_fixtures import CONCEPTS, PROSE, SELECTION, SITUATION, SPINE, review

generation = importlib.import_module("app.story.generate")


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.responses = {}
        self.settings = get_settings().model_copy(
            update={
                "moderate_story_text": False,
                "story_max_attempts": 2,
            }
        )
        self.patchers = [
            patch.object(generation, "get_settings", return_value=self.settings),
            patch("app.story.steps.complete_json", side_effect=self.complete),
            patch("app.generation.llm.prompts.configure_langfuse", return_value=False),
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
            "brief_check": {"ok": True, "reason": "Факты сохранены", "premise_ok": True},
            "concepts": CONCEPTS,
            "concept_review": SELECTION,
            "situation": SITUATION,
            "spine": SPINE,
            "prose": PROSE,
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
        self.assertEqual(result.review["prompt_version"], "v13")
        self.assertEqual(len(result.review["prompts"]), 7)
        self.assertTrue(
            all(
                item["name"].startswith("book/v13/") for item in result.review["prompts"]
            )
        )
        self.assertTrue(
            all(len(item["sha256"]) == 64 for item in result.review["prompts"])
        )

    def test_missing_editor_cannot_pass_as_a_positive_review(self):
        for key in ("child_editor", "sequence_editor", "meaning_editor", "premise_ok"):
            verdict = review()
            del verdict[key]
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, "review_schema"):
                _normalize_review(verdict, 4)

    def rejected(self, **overrides):
        self.settings.story_max_attempts = 1
        with self.assertRaises(StoryQualityError) as raised:
            self.generate(**overrides)
        self.assertEqual(len(raised.exception.audit["attempts"]), 1)
        self.assertTrue(all(count == 1 for count in self.counts().values()))
        return raised.exception.audit

    def test_sequence_failure_cannot_pass_with_one_attempt(self):
        verdict = review()
        verdict["sequence_editor"]["continuity"] = {"ok": False, "reason": "Pages 2 and 3 conflict"}
        self.responses["review"] = [verdict]
        self.assertEqual(self.rejected()["final"]["repair"], "plan")

    def test_story_checks_overrule_general_approval_and_unrelated_wording_edits(self):
        for name, reason in (
            ("motivation", "Уже прочла предупреждение, но повторяет тот же шаг без причины"),
            ("setup", "В последней сцене появляется неизвестный спасательный механизм"),
            ("emotional_payoff", "Завершён только список дел"),
        ):
            with self.subTest(check=name):
                self.calls.clear()
                verdict = review("prose")
                verdict["ok"] = True
                verdict["sequence_editor"][name].update(ok=False, reason=reason)
                self.responses["review"] = [verdict]
                final = self.rejected()["final"]
                self.assertFalse(final["ok"])
                self.assertEqual(final["repair"], "plan")
                feedback = generation._feedback(final)
                pages = "1 → 4" if name == "emotional_payoff" else "2 → 3"
                self.assertEqual(feedback["reasons"], [f"{name} (стр. {pages}): {reason}"])

    def test_ending_can_be_repaired_on_its_page_without_replanning(self):
        bad = review("prose", "ending")
        bad["sequence_editor"]["emotional_payoff"].update(
            ok=False, reason="Пропал ответ на приглашение",
        )
        bad["pages"][3].update(ok=False, problem="Сухая концовка", fix="Вернуть отклик")
        self.responses["review"] = [bad, review()]
        ending = "«Это мне?» Маша протянула конверт и затаила дыхание. «Приду!»"
        self.responses["revise"] = [{"pages": [{"page": 4, "text": ending}]}]
        result = self.generate()
        self.assertEqual(result.review["attempts"][1]["changed_pages"], [4])
        self.assertEqual(self.counts()["prose"], 1)
        self.assertEqual(self.counts()["spine"], 1)
        self.assertEqual(self.counts()["review"], 2)
        self.assertIn(ending, self.calls[-1][1]["prose_json"])

    def test_scene_evidence_is_required_and_must_follow_text_order(self):
        for name in ("motivation", "setup", "emotional_payoff"):
            missing = review()
            del missing["sequence_editor"][name]
            with self.subTest(missing=name), self.assertRaisesRegex(RuntimeError, "review_schema"):
                _normalize_review(missing, 4)
            for basis, scene in ((None, 3), (0, 3), (4, 2), (1, 5)):
                data = review()
                data["sequence_editor"][name].update(basis_page=basis, scene_page=scene)
                with self.subTest(check=name, pages=(basis, scene)), self.assertRaisesRegex(RuntimeError, name):
                    _normalize_review(data, 4)

    def test_missing_setup_is_a_story_defect_not_a_format_retry(self):
        verdict = review()
        verdict["sequence_editor"]["setup"].update(
            ok=False, basis_page=None, reason="Дверь открывает внезапно появившийся ключ",
        )
        self.responses["review"] = [verdict]
        self.assertEqual(self.rejected()["final"]["repair"], "plan")
        self.assertEqual(self.counts()["review"], 1)

    def test_quiet_ending_can_resolve_the_story_within_one_scene(self):
        verdict = review()
        verdict["sequence_editor"]["emotional_payoff"].update(
            basis_page=4, scene_page=4, reason="Подвинулась, оставив рядом место для друга",
        )
        self.assertTrue(_normalize_review(verdict, 4)["ok"])

    def test_world_mismatch_skips_first_choice_and_bad_reserves_in_one_pass(self):
        selection = deepcopy(SELECTION)
        for item in selection["candidates"][:2]:
            item.update(premise_ok=False, reason="Экспедицию заменили игрой на кухне")
        self.responses["concept_review"] = [selection]
        result = self.generate(theme_id="dinosaur-expedition", problem="")
        self.assertEqual(result.review["attempts"][0]["selected"]["id"], 3)
        self.assertEqual(len(self.calls), 7)
        self.assertEqual(self.counts()["prose"], 1)

    def test_three_imitation_plots_stop_before_planning(self):
        selection = deepcopy(SELECTION)
        for item in selection["candidates"]:
            item.update(premise_ok=False, reason="Вместо погружения показан сон")
        self.responses["concept_review"] = [selection, selection]
        with self.assertRaises(StoryQualityError):
            self.generate(theme_id="undersea-voyage", problem="")
        self.assertEqual(self.counts(), {"concepts": 2, "concept_review": 2})

    def test_world_mismatch_overrides_approval_at_either_reading(self):
        for stage in ("review", "brief_check"):
            self.calls.clear()
            bad = review() if stage == "review" else {"ok": True, "reason": "Всё было сном"}
            self.responses[stage] = [{**bad, "premise_ok": False}]
            with self.subTest(stage=stage):
                result = self.rejected(theme_id="treasure-hunt", problem="")["final"]
                self.assertFalse(result["ok"])
                self.assertEqual(result["repair"], "concept")
                self.assertEqual(self.calls[-1][0], stage)

    def test_requested_play_and_custom_settings_reach_both_readers(self):
        for theme, request, expected in (
            ("pretend-play", "", "придумать роли"),
            ("dragon-flight", "", "дракончик"),
            ("family-evening", "", "дома"),
            (None, "Башня стоит на облаке.", "на облаке"),
            ("treasure-hunt", "Разыграем поиск дома.", "Разыграем поиск дома"),
        ):
            for register in ("life", "wonder"):
                with self.subTest(theme=theme, register=register):
                    self.calls.clear()
                    verdict = review()
                    verdict["facts"] = (
                        [{"source": request, "page": 1, "quote": "Маша"}] if request else []
                    )
                    self.responses["review"] = [verdict]
                    self.generate(theme_id=theme, learning_goal=request, problem=request, register=register)
                    for _, variables in self.calls:
                        self.assertIn(expected, variables["narrative_block"] + variables["client_block"])
                    self.assertEqual(len(self.calls), 7)

    def test_new_spine_cannot_silently_change_assigned_moves(self):
        situation = _Situation.model_validate(SITUATION)
        situation.moves.pop()
        spine = _Spine.model_validate(SPINE)
        spine.pages[-1].move = 3
        with self.assertRaisesRegex(RuntimeError, "распределение"):
            _ensure_spine(spine, 4, situation, [1, 1, 2, 3])
        _ensure_spine(spine, 4, situation, [1, 2, 3, 3])

    def test_every_editorial_step_receives_request_without_photo_description(self):
        self.generate()
        for name, variables in self.calls:
            with self.subTest(stage=name):
                self.assertIn("Боится лифта", variables["client_block"])
                self.assertIn("по умолчанию исключи", variables["client_block"])
                self.assertNotIn("character_bible", variables)
                if name == "brief_check":
                    self.assertEqual(set(variables), {"client_block", "narrative_block", "prose_json", "age_hint", "register_block", "format_note"})
                    continue
                self.assertIn("Без волшебства", variables["register_block"])

    def test_profile_is_context_not_evidence_and_card_alone_gets_independent_review(self):
        context = {"profile": {
            "interests": ["кометы"], "avoid": ["пауки"],
            "setbacks": ["Ищет другой способ"], "personal_detail": "Говорит «полетели!»",
        }}
        self.generate(child_context=context)
        self.assertEqual(len(self.calls), 7)
        for name, variables in self.calls:
            with self.subTest(stage=name):
                self.assertIn("Ищет другой способ", variables["client_block"])
                self.assertIn("Говорит «полетели!»", variables["client_block"])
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

    def test_single_edit_is_checked_in_place_without_another_generation(self):
        verdict = review()
        verdict["pages"][0]["replacement"] = "Маша вышла на площадку."
        self.responses["review"] = [verdict]
        result = self.generate()
        self.assertEqual(result.book.pages[0].text, "Маша вышла на площадку.")
        self.assertIn("Маша вышла на площадку.", self.calls[-1][1]["prose_json"])
        self.assertEqual(result.review["final"]["pages"][0]["original"], PROSE["pages"][0]["text"])
        self.assertEqual(self.counts(), Counter(["concepts", "concept_review", "situation", "spine", "prose", "review", "brief_check"]))

    def test_selected_reason_reaches_writer_but_not_independent_reader(self):
        self.generate()
        calls = dict(self.calls)
        for stage in ("situation", "spine", "prose"):
            self.assertEqual(calls[stage]["focus"], "Specific reason 2")
        self.assertNotIn("focus", calls["brief_check"])
        self.assertNotIn("spine_json", calls["brief_check"])
        self.assertIn("moves", json.loads(calls["spine"]["situation_json"]))
        for stage in ("prose", "review"):
            self.assertNotIn("moves", json.loads(calls[stage]["situation_json"]))
            self.assertEqual(json.loads(calls[stage]["spine_json"]), SPINE)
        self.assertEqual(len(self.calls), 7)

    def test_repair_only_flagged_pages_then_check_the_whole_story(self):
        bad = review("prose")
        bad["pages"][2].update(ok=False, problem="Длинная реплика", fix="Сократить")
        self.responses["review"] = [bad, review()]
        self.responses["revise"] = [{"pages": [
            {"page": 3, "text": "«Вместе?» — попросила Маша."},
            {"page": 1, "text": "Маша сжала конверт."},
        ]}]
        result = self.generate()
        self.assertEqual(self.counts()["review"], 2)
        self.assertEqual(self.counts()["prose"], 1)
        self.assertEqual(self.counts()["spine"], 1)
        self.assertEqual(len(self.calls), 9)
        self.assertEqual(result.review["attempts"][1]["changed_pages"], [1, 3])
        uses = {p["name"]: p["uses"] for p in result.review["prompts"]}
        self.assertEqual(uses["book/v13/prose"], 1)
        self.assertEqual(uses["book/v13/review"], 2)
        self.assertIn("Длинная реплика", dict(self.calls)["revise"]["feedback_json"])
        for n in (1, 3):
            self.assertEqual(result.book.pages[n].text, PROSE["pages"][n]["text"])
        for stage, variables in self.calls[-2:]:
            self.assertIn(stage, {"review", "brief_check"})
            self.assertIn("Маша сжала конверт", variables["prose_json"])

    def test_local_brief_failure_does_not_discard_approved_concept(self):
        self.responses["brief_check"] = [
            {"ok": False, "reason": "Уточнить мотив", "premise_ok": True, "repair": "prose", "pages": [1]},
            {"ok": True, "reason": "Мотив понятен", "premise_ok": True},
        ]
        self.responses["revise"] = [{"pages": [{"page": 1, "text": "Подруга ждала Машу."}]}]
        result = self.generate()
        self.assertTrue(result.review["final"]["ok"])
        self.assertEqual(self.counts()["brief_check"], 2)
        self.assertEqual(self.counts()["concepts"], 1)
        self.assertEqual(self.counts()["prose"], 1)
        self.assertEqual(len(self.calls), 10)

    def test_disallow_unrequested_duplicate_missing_or_unchanged_pages(self):
        for pages in ([2], [1, 1], [], [1, 4], [1]):
            self.calls.clear()
            self.responses["review"] = [review("prose")]
            self.responses["revise"] = [{"pages": [
                {"page": n, "text": PROSE["pages"][n-1]["text"]} for n in pages
            ]}]
            with self.subTest(pages=pages), self.assertRaises(StoryQualityError):
                self.generate()
            self.assertEqual(self.calls[-1][0], "revise")

    def test_repaired_text_must_still_pass_independent_reading(self):
        self.responses["review"] = [review("prose"), review()]
        self.responses["revise"] = [{"pages": [{"page": 1, "text": "Дверь исчезла."}]}]
        self.responses["brief_check"] = [{"ok": False, "reason": "Нарушена логика", "premise_ok": True, "repair": "plan"}]
        with self.assertRaises(StoryQualityError) as error:
            self.generate()
        self.assertEqual(len(error.exception.audit["attempts"]), 2)
        self.assertFalse(error.exception.audit["final"]["brief_check"]["ok"])
        self.assertEqual(self.counts()["prose"], 1)

    def test_invalid_brief_verdict_does_not_repeat_the_writer_or_editor(self):
        self.responses["brief_check"] = [{"ok": False, "reason": "Нет указания на тип проблемы", "premise_ok": True}]
        result = self.generate()
        self.assertEqual(result.review["attempts"][1]["stage"], "brief_check")
        self.assertEqual(self.counts()["brief_check"], 2)
        self.assertEqual(len(self.calls), 8)

    def test_bad_evidence_or_incomplete_review_only_rechecks_the_text(self):
        invalid, incomplete = review(), review()
        invalid["facts"][0]["quote"] = "Чужая цитата"
        del incomplete["sequence_editor"]
        for bad in (invalid, incomplete):
            self.calls.clear()
            self.responses["review"] = [bad, review()]
            result = self.generate()
            self.assertEqual(result.review["attempts"][1]["stage"], "review")
            self.assertEqual(self.counts()["review"], 2)
            self.assertEqual(len(self.calls), 8)
            self.assertNotEqual(dict(self.calls)["review"]["review_feedback"], "{}")

    def test_plan_repair_preserves_concept_and_passes_reasons(self):
        self.responses["review"] = [review("plan", "causality"), review()]
        revised = deepcopy(SPINE)
        revised["pages"][0]["action"] = "Маша спешит к подруге на праздник."
        self.responses["spine"] = [SPINE, revised]
        result = self.generate()
        self.assertEqual(self.counts()["concepts"], 1)
        self.assertEqual(self.counts()["situation"], 2)
        self.assertIn("A specific defect", dict(self.calls)["situation"]["feedback_json"])
        self.assertEqual(result.review["attempts"][1]["selected"]["id"], 2)

    def test_identical_rejected_plan_stops_before_another_text_or_review(self):
        self.responses["review"] = [review("plan", "causality")]
        with self.assertRaises(StoryQualityError):
            self.generate()
        self.assertEqual(self.counts()["review"], 1)
        self.assertEqual(self.counts()["prose"], 1)

    def test_missing_plan_fields_repair_only_the_bad_stage(self):
        for stage, valid, field in (("situation", SITUATION, "moves"), ("spine", SPINE, "pages")):
            self.calls.clear()
            invalid = deepcopy(valid)
            del invalid[field]
            self.responses[stage] = [invalid, valid]
            result = self.generate()
            self.assertEqual(result.review["attempts"][1]["stage"], stage)
            self.assertIn(field, dict(self.calls)[stage]["format_note"])
            self.assertEqual(self.counts()[stage], 2)
            self.assertEqual(len(self.calls), 8)

    def test_different_approved_idea_used_only_on_actual_concept_failure(self):
        selection = deepcopy(SELECTION)
        selection["candidates"][0]["ok"] = False
        self.responses["concept_review"] = [selection]
        alternate = deepcopy(SITUATION)
        alternate["hero_want"] = "Meet a friend"
        self.responses["situation"] = [SITUATION, alternate]
        other = deepcopy(PROSE)
        other["pages"][0]["text"] = "За дверью ждала подруга."
        self.responses["prose"] = [PROSE, other]
        self.responses["brief_check"] = [{"ok": False, "reason": "Подмена", "premise_ok": True, "repair": "concept"}]
        result = self.generate()
        self.assertEqual(self.counts()["concepts"], 1)
        self.assertEqual(self.counts()["concept_review"], 1)
        self.assertEqual(result.review["attempts"][1]["selected"]["id"], 3)
        self.assertIn("Подмена", dict(self.calls)["situation"]["feedback_json"])

    def test_failed_ideas_and_failed_book_share_one_budget_even_with_old_setting(self):
        self.settings.story_max_attempts = 3
        selection = deepcopy(SELECTION)
        selection["selected_id"] = None
        for item in selection["candidates"]:
            item["ok"] = False
        self.responses["concept_review"] = [selection, SELECTION]
        self.responses["review"] = [review("prose")]
        with self.assertRaises(StoryQualityError) as error:
            self.generate()
        self.assertEqual(len(error.exception.audit["attempts"]), 2)
        self.assertEqual(self.counts()["concepts"], 2)
        self.assertEqual(self.counts()["prose"], 1)
        self.assertEqual(self.counts()["revise"], 0)

    def test_no_backup_idea_allows_one_new_selection_but_never_a_third_book(self):
        only_one = deepcopy(SELECTION)
        for candidate in only_one["candidates"]:
            candidate["ok"] = candidate["id"] == only_one["selected_id"]
        other = deepcopy(CONCEPTS)
        other["candidates"][1]["premise"] = "Новый замысел"
        alternate = deepcopy(SITUATION)
        alternate["hero_want"] = "Help a friend"
        second = deepcopy(PROSE)
        second["pages"][0]["text"] = "Маша спешила к подруге."
        self.responses["concept_review"] = [only_one, SELECTION]
        self.responses["concepts"] = [CONCEPTS, other]
        self.responses["situation"] = [SITUATION, alternate]
        self.responses["prose"] = [PROSE, second]
        self.responses["brief_check"] = [
            {"ok": False, "reason": "Подмена главного обстоятельства", "premise_ok": True, "repair": "concept"}
        ] * 2
        with self.assertRaises(StoryQualityError) as error:
            self.generate()
        self.assertEqual(len(error.exception.audit["attempts"]), 2)
        self.assertEqual(self.counts()["prose"], 2)
        self.assertEqual(len(self.calls), 14)

    def test_editor_receives_local_issues_and_can_fix_them_in_one_response(self):
        prose = deepcopy(PROSE)
        prose["pages"][0]["text"] = "слово " * 100
        self.responses["prose"] = [prose]
        verdict = review()
        verdict["pages"][0]["replacement"] = PROSE["pages"][0]["text"]
        self.responses["review"] = [verdict]
        result = self.generate()
        warnings = json.loads(dict(self.calls)["review"]["page_warnings"])
        self.assertIn("максимум 90", warnings["1"][0])
        self.assertEqual(result.review["final"]["pages"][0]["code"], [])
        self.assertEqual(len(self.calls), 7)

    def test_editor_cannot_replace_the_book_or_bypass_local_checks(self):
        for edits in (["текст " * 120], ["Тут", "Там"]):
            self.calls.clear()
            verdict = review()
            for page, edit in zip(verdict["pages"], edits):
                page["replacement"] = edit
            self.responses["review"] = [verdict]
            audit = self.rejected()
            if len(edits) > 1:
                self.assertIn("несколько страниц", audit["attempts"][0]["contract_error"])
            else:
                self.assertFalse(audit["final"]["ok"])

    def test_explicit_single_attempt_budget_stops_after_rejection(self):
        for kind, criterion in (("plan", "causality"), ("concept", "interest"), ("prose", None)):
            self.calls.clear()
            self.responses["review"] = [review(kind, criterion)]
            audit = self.rejected()
            self.assertEqual(audit["final"]["repair"], kind)
            self.assertEqual(self.counts()["prose"], 1)
            self.assertTrue(audit["prompts"])

    def test_single_attempt_budget_rejects_bad_concepts_before_prose(self):
        rejected = deepcopy(SELECTION)
        rejected["selected_id"] = None
        for item in rejected["candidates"]:
            item["ok"] = False
        self.responses["concept_review"] = [rejected]
        self.rejected()
        self.assertEqual(self.counts()["prose"], 0)
        self.assertEqual(self.counts()["situation"], 0)

    def test_short_pages_are_not_padded_to_a_word_floor(self):
        prose = deepcopy(PROSE)
        for n, page in enumerate(prose["pages"]):
            page["text"] = ["Лифт.", "Маша отступила.", "Вместе!", "Вот он."][n]
        self.responses["prose"] = [prose]
        self.assertTrue(self.generate().review["final"]["ok"])
        self.assertEqual(self.counts()["rewrite"], 0)

    def test_foreign_token_stops_without_regeneration(self):
        prose = deepcopy(PROSE)
        prose["pages"][0]["text"] += " Гул echo по лестнице."
        self.responses["prose"] = [prose]
        self.assertIn("echo", self.rejected()["final"]["pages"][0]["code"][0])

    def test_bed_word_is_accepted(self):
        prose = deepcopy(PROSE)
        prose["pages"][0]["text"] = "Кровать стояла возле окна."
        self.responses["prose"] = [prose]
        self.assertTrue(self.generate().review["final"]["ok"])

    def test_mixed_alphabet_word_requires_prose_repair(self):
        prose = deepcopy(PROSE)
        prose["pages"][0]["text"] += " Тuk!"
        self.responses["prose"] = [prose]
        self.assertFalse(self.rejected()["final"]["ok"])

    def test_invented_fact_evidence_requires_revision(self):
        self.responses["brief_check"] = [{"ok": False, "reason": "Подмена запроса", "premise_ok": True, "repair": "concept"}]
        self.assertEqual(self.rejected()["final"]["repair"], "concept")

    def test_paraphrase_is_decided_by_semantic_editor(self):
        prose = deepcopy(PROSE)
        prose["pages"][1]["text"] = "Двери кабины разошлись. Маша отступила."
        self.responses["prose"] = [prose]
        result = self.generate()
        self.assertTrue(result.review["final"]["brief_check"]["ok"])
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
        self.assertFalse(self.rejected()["final"]["ok"])

    def test_nonadjacent_page_copy_requires_replanning(self):
        prose = deepcopy(PROSE)
        prose["pages"][3]["text"] = prose["pages"][0]["text"]
        self.responses["prose"] = [prose]
        self.assertEqual(self.rejected()["final"]["repair"], "plan")

    def test_word_overflow_overrules_positive_llm_verdict(self):
        prose = deepcopy(PROSE)
        prose["pages"][0]["text"] = "слово " * 100
        self.responses["prose"] = [prose]
        self.assertIn("максимум 90", self.rejected()["final"]["pages"][0]["code"][0])

    def test_exact_repeated_pages_are_rejected(self):
        prose = deepcopy(PROSE)
        prose["pages"][1]["text"] = prose["pages"][0]["text"]
        self.responses["prose"] = [prose]
        self.assertEqual(self.rejected()["final"]["repair"], "plan")

    def test_missing_review_criterion_fails_closed(self):
        bad = review()
        del bad["criteria"]["interest"]
        self.responses["review"] = [bad]
        self.assertIn("review_schema", self.rejected()["attempts"][0]["contract_error"])

    def test_family_can_explicitly_request_a_story_about_clothing(self):
        request = "Боится лифта. Надо вернуть другу его шарф."
        self.generate(problem=request)
        for _, variables in self.calls:
            self.assertIn(request, variables["client_block"])
            self.assertNotIn("character_bible", variables)

    def test_invalid_plan_stops_before_prose(self):
        invalid = deepcopy(SPINE)
        invalid["pages"][0]["location_id"] = "missing"
        self.responses["spine"] = [invalid]
        self.assertIn("неизвестное место", self.rejected()["attempts"][0]["contract_error"])
        self.assertEqual(self.counts()["prose"], 0)

    def test_explicit_fact_is_required_even_when_model_approves_its_omission(self):
        audit = self.rejected(theme_id="death", who="pet", scene="literal")
        self.assertIn("назван прямо", audit["final"]["whole_code"])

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
        revised = deepcopy(SPINE)
        revised["pages"][-1]["action"] = "Маша вручает подруге приглашение."
        self.responses["spine"] = [SPINE, revised]
        with self.assertRaises(StoryQualityError):
            self.generate()
        self.assertEqual(self.calls[-1][0], "review")
        self.assertEqual(self.counts()["review"], 2)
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
                _rank_concepts(concepts, _Selection.model_validate(selection))

    def test_duplicate_concept_reviews_are_rejected(self):
        selection = deepcopy(SELECTION)
        selection["candidates"][1]["id"] = 1
        with self.assertRaises(RuntimeError):
            _rank_concepts(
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
        self.assertEqual(remote_prompt_name("review"), "book/v13/review")
        for name in ("design", "image_page", "image_cover"):
            self.assertEqual(remote_prompt_name(name), f"book/v10/{name}")
        self.assertEqual(remote_prompt_name("cast"), "book/v6/cast")
        self.assertEqual(remote_prompt_name("theme_chat"), "book/v2/theme_chat")

    def test_prompt_capture_resets_after_exception(self):
        with patch("app.generation.llm.prompts.configure_langfuse", return_value=False):
            with self.assertRaises(ValueError):
                with capture_prompts() as first:
                    compile_chat("concepts")
                    raise ValueError()
            with capture_prompts() as second:
                compile_chat("review")
            self.assertEqual(len(first), 1)
            self.assertEqual(len(second), 1)
            self.assertEqual(next(iter(second.values()))["name"], "book/v13/review")


if __name__ == "__main__":
    unittest.main()
