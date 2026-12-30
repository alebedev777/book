import io
import json
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi import UploadFile
from PIL import Image
from pydantic import ValidationError

from app.characters.service import owned_character
from app.characters.context import ChildProfile, ContextPatch, context_to_out, story_context
from app.errors import AppError
from app.models import Order
from app.orders.service import _commit_order
from app.routers import child_context as routes
from app.uploads import photo_bytes


def character(context=None):
    return SimpleNamespace(
        id=uuid.uuid4(),
        telegram_user_id=42,
        name="Маша",
        age=5,
        photo_key="hero.jpg",
        looks=[],
        context=context,
        family_setup_open=True,
    )


class ContextTests(unittest.TestCase):
    def test_existing_children_have_unseen_steps(self):
        data = context_to_out(None)
        self.assertEqual(data.profile_status, "unseen")
        self.assertEqual(data.people_status, "unseen")
        self.assertEqual(data.profile.interests, [])
        self.assertEqual(data.profile.personal_detail, "")
        self.assertEqual(data.profile.setbacks, [])

    def test_scene_boundaries_apply_without_a_profile_and_preserve_explicit_topics(self):
        for context in (None, {}, {"profile_status": "skipped"}, {"profile": ChildProfile().model_dump()}):
            with self.subTest(context=context):
                text = story_context(context)
                for phrase in ("страшных персонажей", "погони и опасности", "ссоры и драки",
                               "разлуку с близкими", "болезни и больницы", "смерть и утрату"):
                    self.assertIn(phrase, text)
                self.assertIn("семья прямо выбрала", text)
                self.assertNotIn("avoid", text)

    def test_skip_is_distinct_from_empty_completed(self):
        for status in ("unseen", "skipped", "completed"):
            self.assertEqual(ContextPatch(profile_status=status).profile_status, status)
        with self.assertRaises(ValidationError):
            ChildProfile(interests=["x" * 161])
        with self.assertRaises(ValidationError):
            ChildProfile(personal_detail="x" * 301)
        with self.assertRaises(ValidationError):
            ContextPatch(people=[{}])

    def test_context_for_generation_excludes_disallowed_people_and_storage(self):
        data = {
            "profile": {"interests": ["космос"], "avoid": ["монстры"]},
            "people": [
                {
                    "id": "1",
                    "name": "Анна",
                    "in_stories": True,
                    "photo_key": "private.jpg",
                },
                {"id": "2", "name": "Секрет", "in_stories": False},
            ],
        }
        text = story_context(data)
        self.assertIn("космос", text)
        self.assertIn("монстры", text)
        self.assertIn("Анна", text)
        self.assertNotIn("Секрет", text)
        self.assertNotIn("private.jpg", text)


class ContextApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_owner_query_rejects_missing_or_foreign_child(self):
        db = SimpleNamespace(scalar=AsyncMock(return_value=None))
        with self.assertRaises(AppError) as caught:
            await owned_character(db, uuid.uuid4(), 42)
        self.assertEqual(caught.exception.status_code, 404)
        statement = db.scalar.call_args.args[0]
        self.assertIn("characters.telegram_user_id", str(statement))
        self.assertIn(42, statement.compile().params.values())

    async def test_patch_preserves_people_and_does_not_mutate_previous_context(self):
        old = {"people": [], "people_status": "completed"}
        child = character(old)
        db = SimpleNamespace(commit=AsyncMock())
        with patch.object(routes, "owned_character", AsyncMock(return_value=child)):
            result = await routes.patch_context(
                child.id,
                json.dumps(
                    {
                        "profile": {"interests": ["космос"]},
                        "profile_status": "completed",
                    }
                ),
                {"telegram_user_id": 42},
                db,
            )
        self.assertEqual(result.context.profile.interests, ["космос"])
        self.assertEqual(result.context.people_status, "completed")
        self.assertNotIn("profile", old)

    async def test_new_profile_answers_preserve_previous_family_boundaries(self):
        child = character({"profile": {"avoid": ["Смерть и утрата"], "temperament": ["Любит движение"]}})
        db = SimpleNamespace(commit=AsyncMock())
        with patch.object(routes, "owned_character", AsyncMock(return_value=child)):
            result = await routes.patch_context(
                child.id,
                json.dumps({"profile": {"personal_detail": "  Шепчет «ракета!»  ", "setbacks": ["Просит помочь"]}}),
                {"telegram_user_id": 42},
                db,
            )
        profile = result.context.profile
        self.assertEqual(profile.personal_detail, "Шепчет «ракета!»")
        self.assertEqual(profile.setbacks, ["Просит помочь"])
        self.assertEqual(profile.avoid, ["Смерть и утрата"])
        self.assertEqual(profile.temperament, ["Любит движение"])

    async def test_without_consent_photo_is_never_read_or_uploaded(self):
        child = character()
        photo = SimpleNamespace(filename="photo.jpg", read=AsyncMock())
        db = SimpleNamespace(commit=AsyncMock())
        with (
            patch.object(routes, "owned_character", AsyncMock(return_value=child)),
            patch.object(routes, "require_family_setup", AsyncMock()),
            patch.object(routes, "upload_bytes") as upload,
        ):
            result = await routes.put_person(
                child.id,
                uuid.uuid4(),
                json.dumps(
                    {
                        "role": "Мама",
                        "name": "Анна",
                        "photo_consent": False,
                    }
                ),
                photo,
                {"telegram_user_id": 42},
                db,
            )
        photo.read.assert_not_awaited()
        upload.assert_not_called()
        self.assertIsNone(result.context.people[0].photo_url)

    async def test_revoking_consent_removes_existing_photo_after_commit(self):
        person_id = uuid.uuid4()
        child = character(
            {
                "people": [
                    {
                        "id": str(person_id),
                        "role": "Мама",
                        "name": "Анна",
                        "photo_key": "old.jpg",
                    }
                ]
            }
        )
        db = SimpleNamespace(commit=AsyncMock())
        with (
            patch.object(routes, "owned_character", AsyncMock(return_value=child)),
            patch.object(routes, "require_family_setup", AsyncMock()),
            patch.object(routes, "stop_unpublished", AsyncMock()),
            patch.object(routes, "forget_object") as forget,
        ):
            await routes.put_person(
                child.id,
                person_id,
                json.dumps({"role": "Мама", "name": "Анна"}),
                None,
                {"telegram_user_id": 42},
                db,
            )
        db.commit.assert_awaited_once()
        forget.assert_called_once_with("old.jpg")
        self.assertIsNone(child.context["people"][0]["photo_key"])

    async def test_upload_validates_real_image_and_resizes(self):
        buffer = io.BytesIO()
        Image.new("RGB", (1600, 800)).save(buffer, "PNG")
        raw = await photo_bytes(
            UploadFile(filename="photo.png", file=io.BytesIO(buffer.getvalue()))
        )
        with Image.open(io.BytesIO(raw)) as image:
            self.assertEqual(image.size, (1280, 640))
            self.assertEqual(image.format, "JPEG")
        with self.assertRaises(AppError):
            await photo_bytes(
                UploadFile(filename="fake.jpg", file=io.BytesIO(b"invalid"))
            )

    async def test_order_freezes_context_and_copies_only_allowed_photos(self):
        child = character(
            {
                "profile": {"interests": ["космос"]},
                "people": [
                    {
                        "id": "one",
                        "name": "Анна",
                        "in_stories": True,
                        "photo_key": "original.jpg",
                    },
                    {
                        "id": "two",
                        "name": "Друг",
                        "in_stories": False,
                        "photo_key": "excluded.jpg",
                    },
                ],
            }
        )
        order = Order(id=uuid.uuid4(), character_id=child.id)
        db = SimpleNamespace(
            add=Mock(),
            flush=AsyncMock(),
            get=AsyncMock(return_value=child),
            commit=AsyncMock(),
            refresh=AsyncMock(),
            rollback=AsyncMock(),
        )
        with (
            patch("app.orders.service.reserve_order_book", AsyncMock()),
            patch(
                "app.orders.context.download_bytes", return_value=b"photo"
            ) as download,
            patch("app.orders.context.upload_bytes") as upload,
        ):
            await _commit_order(db, order, 42)
        self.assertEqual(len(order.child_context["people"]), 1)
        self.assertTrue(
            order.child_context["people"][0]["photo_key"].startswith(
                f"orders/{order.id}/"
            )
        )
        download.assert_called_once_with("original.jpg")
        upload.assert_called_once()
        child.context["profile"]["interests"].append("музыка")
        self.assertEqual(order.child_context["profile"]["interests"], ["космос"])
        self.assertEqual(child.context["people"][0]["photo_key"], "original.jpg")


class CastContextTests(unittest.TestCase):
    def test_cast_links_only_known_allowed_people(self):
        from app.generation.art.director import collect_cast
        from app.schemas import StoryBook, StoryPage

        book = StoryBook(
            title="Сад",
            hero_name="Маша",
            pages=[StoryPage(page=1, text="Маша и мама.")],
        )
        context = {
            "people": [
                {"id": "mom", "name": "Анна", "role": "Мама", "in_stories": True},
                {"id": "dad", "name": "Пётр", "role": "Папа", "in_stories": False},
            ]
        }
        people = [
            {"id": "mother", "name": "Анна", "source_person_id": "mom", "pages": [1]},
            {"id": "father", "name": "Пётр", "source_person_id": "dad", "pages": [1]},
        ]
        with patch(
            "app.generation.art.director.complete_json", return_value={"people": people}
        ) as complete:
            cast = collect_cast(
                book,
                character_bible="child",
                child_age=5,
                situation={},
                child_context=context,
            )
        self.assertEqual(cast[1].source_person_id, "mom")
        self.assertIsNone(cast[2].source_person_id)
        supplied = json.loads(complete.call_args.kwargs["situation_json"])[
            "known_people"
        ]
        self.assertEqual([person["id"] for person in supplied], ["mom"])

    def test_cast_image_uses_photo_when_supplied_and_keeps_text_fallback(self):
        from app.generation.images.generator import generate_cast_reference
        from app.schemas import CastMember

        member = CastMember(id="mother", name="Анна", kind="adult")
        with patch(
            "app.generation.images.generator.request_image", return_value=b"sheet"
        ) as request:
            generate_cast_reference(member, style_prompt="ink", photo_reference=b"mom")
            self.assertEqual(request.call_args.kwargs["references"], [b"mom"])
            generate_cast_reference(member, style_prompt="ink")
            self.assertEqual(request.call_args.kwargs["references"], [])
