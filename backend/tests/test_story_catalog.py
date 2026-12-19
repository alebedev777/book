import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from app.catalog import format_class_brief, get_theme_title, load_public_doors
from app.orders_service import create_order


class StoryCatalogTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.character = SimpleNamespace(telegram_user_id=42, context={})
        self.db = SimpleNamespace(
            add=Mock(), flush=AsyncMock(), get=AsyncMock(return_value=self.character),
            commit=AsyncMock(), refresh=AsyncMock(), rollback=AsyncMock(),
        )
        self.enterContext(patch("app.orders_service.count_active_orders", AsyncMock(return_value=0)))
        self.enterContext(patch("app.orders_service.reserve_order_book", AsyncMock()))

    async def order(self, door, theme, **options):
        return await create_order(
            self.db, order_id=uuid.uuid4(), telegram_user_id=42, character_id=uuid.uuid4(),
            door_id=door, theme_id=theme, custom_theme=None, style_id="watercolor",
            child_name="Маша", child_age=5, photo_key="photo.jpg", **options,
        )

    async def test_every_public_card_can_be_ordered_without_an_incident(self):
        doors = load_public_doors()
        self.assertEqual(len(doors), 6)
        ids = set()
        for door in doors:
            for card in door.classes:
                with self.subTest(theme=card.id):
                    self.assertNotIn(card.id, ids)
                    ids.add(card.id)
                    who = card.who[0].id if card.who else None
                    order = await self.order(door.id, card.id, story_who=who)
                    self.assertIsNone(order.story_problem)
                    self.assertIn(card.promise, format_class_brief(order.theme_id, who=who or ""))
        self.assertNotIn("death", ids)
        self.assertNotEqual(get_theme_title("death"), "death")
        with self.assertRaisesRegex(ValueError, "story_required"):
            await self.order("hard", "death")

    async def test_adventure_keeps_parent_detail_and_archived_books_keep_their_plot(self):
        order = await self.order("adventure", "treasure-hunt", story_problem="Капитан любит звёзды")
        self.assertEqual(order.story_problem, "Капитан любит звёзды")
        self.assertEqual(order.story_register, "life")
        magical = await self.order("adventure", "treasure-hunt", story_register="wonder")
        self.assertEqual(magical.story_register, "wonder")
        self.assertIn("карту", format_class_brief(order.theme_id))
        self.assertIn("вагон", format_class_brief("last-carriage"))

    async def test_focus_reaches_brief_and_conflicting_selection_rolls_back(self):
        focus = "Первым минутам в группе после ухода"
        order = await self.order("school", "morning-goodbye", story_scene=focus)
        self.assertIn(focus, format_class_brief(order.theme_id, scene=order.story_scene))
        self.character.context = {"profile": {"avoid": ["Смерть и утрата"]}}
        with self.assertRaisesRegex(ValueError, "excluded_theme"):
            await self.order("hard", "remembering", story_who="grandma")
        self.db.rollback.assert_awaited_once()
