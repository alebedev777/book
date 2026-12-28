import asyncio
import json
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import call, patch

from PIL import Image

from app.config import get_settings
from app.models import DeliveryStatus, OrderStatus
from app.orders.present import resend_book
from app.worker.delivery import deliver_book
from app.worker.demo_book import demo_image


class BookDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.order = SimpleNamespace(
            id=uuid.uuid4(), telegram_user_id=42, status=OrderStatus.done, is_gift=True,
            story_json={"title": "Сказка", "adult_note": "Почитайте вместе", "pages": [{}]},
            pdf_key="book.pdf", cover_key="cover.jpg", preview_keys=["01.jpg", "02.jpg"],
        )
        self.enterContext(patch.multiple(
            get_settings(), bot_token="test", book_video_enabled=True, routerai_api_key="test",
        ))
        self.download = self.enterContext(patch("app.orders.present.download_bytes"))
        client = self.enterContext(patch("app.telegram.notify.httpx.Client"))
        self.post = client.return_value.__enter__.return_value.post

    def test_first_delivery_and_resend_each_send_one_document_with_cover_and_buttons(self):
        self.download.side_effect = [b"%PDF", demo_image(0)] * 2
        with patch("app.worker.delivery.SyncSession") as sessions:
            session = sessions.return_value.__enter__.return_value
            session.execute.return_value.rowcount = 1
            session.get.return_value = self.order
            deliver_book(str(self.order.id))
            self.assertEqual(self.order.delivery_status, DeliveryStatus.sent)
            self.post.assert_called_once()
        asyncio.run(resend_book(self.order))
        self.assertEqual(self.download.call_args_list, [call("book.pdf"), call("cover.jpg")] * 2)
        self.assertEqual(self.post.call_count, 2)
        for request in self.post.call_args_list:
            self.assertTrue(request.args[0].endswith("/sendDocument"))
            data, files = request.kwargs["data"], request.kwargs["files"]
            self.assertIn("Почитайте вместе", data["caption"])
            rows = json.loads(data["reply_markup"])["inline_keyboard"]
            self.assertIn(f"video={self.order.id}", rows[0][0]["web_app"]["url"])
            self.assertIn(f"print={self.order.id}", rows[1][0]["web_app"]["url"])
            self.assertIn("web_app", rows[1][0])
            self.assertEqual(files["document"][1].getvalue(), b"%PDF")
            thumb = files["thumbnail"][1]
            self.assertLess(len(thumb.getvalue()), 200_000)
            with Image.open(thumb) as image:
                self.assertEqual(image.format, "JPEG")
                self.assertEqual(image.size, (320, 320))

    def test_broken_cover_uses_first_available_page(self):
        self.download.side_effect = [b"%PDF", b"broken", demo_image(1)]
        with self.assertLogs("app.orders.present", level="WARNING"):
            asyncio.run(resend_book(self.order))
        self.post.assert_called_once()
        self.assertIn("thumbnail", self.post.call_args.kwargs["files"])
        self.assertEqual(self.download.call_args, call("01.jpg"))

    def test_missing_images_still_send_pdf_and_surface_telegram_errors(self):
        self.order.cover_key = None
        self.download.side_effect = [b"%PDF", FileNotFoundError(), FileNotFoundError()]
        self.post.return_value.raise_for_status.side_effect = RuntimeError("rejected")
        with self.assertLogs("app.orders.present", level="WARNING"), self.assertRaisesRegex(RuntimeError, "rejected"):
            asyncio.run(resend_book(self.order))
        self.post.assert_called_once()
        self.assertEqual(list(self.post.call_args.kwargs["files"]), ["document"])
