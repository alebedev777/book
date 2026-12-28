import re
import unittest
import uuid
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.generation.media.art_director import direct_book
from app.config import get_settings
from app.generation.media.image_generator import generate_hero_reference, generate_page_image
from app.models import OrderStatus
from app.generation.render.pdf_builder import build_pdf
from app.generation.llm.prompts import capture_prompts, compile_chat
from app.schemas import CastMember
from app.story import GeneratedStory, StoryQualityError
from app.story.models import _Prose, _Situation, _Spine
from app.story.shape import _book_from_prose
from app.worker import pipeline, pictures
from app.worker.demo_book import demo_image
from story.story_fixtures import DESIGN, PROSE, SITUATION, SPINE, review


def book():
    result = _book_from_prose(
        _Prose.model_validate(PROSE),
        _Spine.model_validate(SPINE),
        _Situation.model_validate(SITUATION),
    )
    result.cast = [
        CastMember(
            id="hero",
            name="Маша",
            kind="child",
            look="white T-shirt",
            pages=[1, 2, 3, 4],
        )
    ]
    return result


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.order = SimpleNamespace(
            child_context=None,
            id=uuid.uuid4(),
            telegram_user_id=1,
            child_name="Маша",
            child_age=7,
            theme_id="fear",
            custom_theme=None,
            style_id="anime",
            story_problem="Боится лифта",
            story_register="life",
            story_who="",
            story_scene="",
            character_id=None,
            story_json=None,
            status=OrderStatus.pending,
            is_gift=False,
        )
        self.session = Mock()
        self.session.get.return_value = self.order
        self.workflow = Mock()
        self.mocks = {}
        for name in (
            "_resolve_character_bible",
            "generate_story",
            "collect_cast",
            "direct_book",
            "render_book",
            "build_pdf",
            "upload_bytes",
            "refund_order_book",
            "send_text_sync",
        ):
            patcher = patch.object(pipeline, name)
            self.mocks[name] = patcher.start()
            self.workflow.attach_mock(self.mocks[name], name)
            self.addCleanup(patcher.stop)
        self.mocks["_resolve_character_bible"].return_value = (
            "white T-shirt",
            b"photo",
            None,
        )
        self.mocks["render_book"].return_value = ([b"image"] * 4, b"cover", b"hero")
        self.mocks["build_pdf"].return_value = b"%PDF"
        for patcher in (
            patch.object(
                pipeline,
                "settings",
                get_settings().model_copy(
                    update={"openai_api_key": "test", "mvp_pages": 4}
                ),
            ),
            patch.object(pipeline.celery_app, "send_task"),
            patch.object(pipeline, "record_insight"),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_quality_failure_stops_images_refunds_and_is_not_retried_by_celery(self):
        audit = {"final": {"ok": False}, "attempts": [{"attempt": 2}]}
        self.mocks["generate_story"].side_effect = StoryQualityError(audit)
        with self.assertRaisesRegex(RuntimeError, "generation_failed"):
            pipeline.run_book_pipeline(self.order, self.session)
        self.mocks["_resolve_character_bible"].assert_not_called()
        self.mocks["collect_cast"].assert_not_called()
        self.mocks["render_book"].assert_not_called()
        self.mocks["build_pdf"].assert_not_called()
        self.mocks["refund_order_book"].assert_called_once()
        self.assertEqual(self.order.status, OrderStatus.failed)
        self.assertEqual(self.order.error_code, "story_quality_failed")
        self.assertEqual(self.order.story_json["generation"]["review"], audit)

    def test_accepted_story_uses_same_appearance_and_plan_for_art_and_saves_audit(self):
        generated = GeneratedStory(
            book(), SITUATION, SPINE, {"final": review(), "prompt_version": "v6"}
        )
        self.mocks["generate_story"].return_value = generated
        pipeline.run_book_pipeline(self.order, self.session)
        names = [call[0] for call in self.workflow.mock_calls]
        self.assertLess(
            names.index("generate_story"), names.index("_resolve_character_bible")
        )
        self.assertLess(names.index("generate_story"), names.index("render_book"))
        self.assertNotIn("character_bible", self.mocks["generate_story"].call_args.kwargs)
        for stage in ("collect_cast", "direct_book", "render_book"):
            self.assertEqual(self.mocks[stage].call_args.kwargs["character_bible"], "white T-shirt")
        self.assertEqual(self.mocks["direct_book"].call_args.kwargs["spine"], SPINE)
        self.assertEqual(self.mocks["generate_story"].call_args.kwargs["page_count"], 10)
        self.assertEqual(self.order.status, OrderStatus.done)
        self.assertEqual(
            self.order.story_json["generation"]["review"]["prompt_version"], "v6"
        )

    def test_image_error_refunds_without_restarting_paid_generation(self):
        self.mocks["generate_story"].return_value = GeneratedStory(book(), SITUATION, SPINE, {})
        self.mocks["render_book"].side_effect = TimeoutError
        with self.assertRaisesRegex(RuntimeError, "generation_failed"):
            pipeline.run_book_pipeline(self.order, self.session)
        self.mocks["generate_story"].assert_called_once()
        self.mocks["render_book"].assert_called_once()
        self.mocks["refund_order_book"].assert_called_once()
        self.assertEqual(self.order.status, OrderStatus.failed)

    def test_duplicate_delivery_cannot_restart_a_claimed_order(self):
        from app.worker import tasks

        with patch.object(tasks, "SyncSession") as sessions, patch.object(
            tasks, "run_book_pipeline"
        ) as run, patch.object(tasks, "flush_langfuse"):
            session = sessions.return_value.__enter__.return_value
            session.get.return_value = self.order
            for status in OrderStatus:
                if status != OrderStatus.pending:
                    self.order.status = status
                    tasks.generate_book_task.run(str(self.order.id))
            run.assert_not_called()
            self.assertTrue(session.get.call_args.kwargs["with_for_update"])

    def test_gift_uses_four_pages(self):
        self.order.is_gift = True
        self.mocks["generate_story"].return_value = GeneratedStory(
            book(), SITUATION, SPINE, {"final": review()}
        )
        pipeline.run_book_pipeline(self.order, self.session)
        self.assertEqual(self.mocks["generate_story"].call_args.kwargs["page_count"], 4)


class ArtTests(unittest.TestCase):
    def test_portrait_uses_photo_for_likeness_only(self):
        with patch("app.generation.media.image_generator.request_image", return_value=b"image") as request:
            generate_hero_reference(
                style_prompt="watercolor", character_bible="child", photo_reference=b"photo",
            )
        self.assertIn("Ignore the reference outfit", request.call_args.args[0])
        self.assertEqual(request.call_args.kwargs["references"], [b"photo"])

    def test_art_director_receives_plan_and_preserves_canonical_page_world(self):
        item = book()
        with patch(
            "app.generation.media.art_director.complete_json", return_value=deepcopy(DESIGN)
        ) as llm:
            direct_book(
                item,
                character_bible="white T-shirt",
                style_prompt="ink",
                child_age=7,
                situation=SITUATION,
                spine=SPINE,
            )
        self.assertIn("Visual information", llm.call_args.kwargs["spine_json"])
        self.assertIn("Blue walls", item.pages[0].setting)
        self.assertEqual(item.pages[-1].props, "")
        self.assertIn("red folded", item.props)

    def test_unknown_cast_member_cannot_be_silently_removed(self):
        design = deepcopy(DESIGN)
        design["pages"][0]["in_frame"] = ["hero", "invented"]
        with (
            patch("app.generation.media.art_director.complete_json", return_value=design),
            self.assertRaisesRegex(RuntimeError, "состав кадра"),
        ):
            direct_book(
                book(),
                character_bible="white T-shirt",
                style_prompt="ink",
                child_age=7,
                situation=SITUATION,
                spine=SPINE,
            )

    def test_image_prompt_contains_canonical_location_and_only_page_props(self):
        with (
            patch("app.generation.llm.prompts.configure_langfuse", return_value=False),
            patch(
                "app.generation.media.image_generator.request_image", return_value=b"image"
            ) as request,
        ):
            generate_page_image(
                style_prompt="ink",
                illustration_scene="A child delivering a letter",
                references=[],
                setting="Blue hallway, grey lift doors",
                props="red envelope",
            )
        prompt = request.call_args.args[0]
        self.assertIn("Blue hallway, grey lift doors", prompt)
        self.assertIn("red envelope", prompt)
        self.assertNotIn("{{", prompt)

    def test_render_passes_page_world_to_image_generation(self):
        item = book()
        order = SimpleNamespace(
            child_context=None,
            id=uuid.uuid4(), cover_key=None, child_age=7, character_id=None
        )
        with (
            patch.object(
                pictures,
                "settings",
                get_settings().model_copy(update={"openai_api_key": "test"}),
            ),
            patch.object(pictures, "upload_bytes"),
            patch.object(pictures, "download_bytes", return_value=b"hero"),
            patch.object(pictures, "generate_cover_image", return_value=b"cover"),
            patch.object(
                pictures, "generate_page_image", return_value=b"page"
            ) as render,
        ):
            pictures.render_book(
                Mock(),
                order,
                item,
                style_prompt="ink",
                character_bible="white shirt",
                photo=None,
                reused=("white shirt", "hero.jpg"),
                hero_sheet=None,
            )
        self.assertEqual(render.call_count, 4)
        self.assertEqual(
            render.call_args_list[0].kwargs["props"], "A red folded paper envelope"
        )
        self.assertEqual(render.call_args_list[-1].kwargs["props"], "")
        self.assertIn("Blue walls", render.call_args_list[0].kwargs["setting"])

    def test_pdf_accepts_extended_story_schema(self):
        pdf = build_pdf(
            book=book(),
            page_images=[demo_image(n) for n in range(4)],
            cover_image=demo_image(0),
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertEqual(len(re.findall(rb"/Type /Page\b", pdf)), 5)

    def test_remote_prompt_version_and_template_are_recorded(self):
        remote = SimpleNamespace(
            prompt=[{"role": "system", "content": "Remote template"}],
            version=7,
            compile=lambda **kw: [{"role": "system", "content": "Remote template"}],
        )
        with (
            patch("app.generation.llm.prompts.configure_langfuse", return_value=True),
            patch("app.generation.llm.prompts._langfuse_prompt", return_value=remote),
        ):
            with capture_prompts() as usage:
                compile_chat("review")
        record = next(iter(usage.values()))
        self.assertEqual(record["version"], 7)
        self.assertEqual(record["source"], "langfuse")


if __name__ == "__main__":
    unittest.main()
