import io
import json
import shutil
import subprocess
import unittest
import uuid
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from botocore.exceptions import ClientError

from app.book_video import RATE, render_video, synthesize
from app.bot_notify import _book_buttons
from app.config import get_settings
from app.models import OrderStatus
from app.schemas import StoryPage
from app.worker.demo_book import demo_image
from app.worker.video import deliver_video, video_for_book
from bot.main import on_book_video


class VideoTests(unittest.TestCase):
    def setUp(self):
        self.oid = uuid.uuid4()
        self.pages = [StoryPage(page=index, text=f"Страница {index}") for index in (1, 2)]
        settings = patch.multiple(get_settings(), book_video_enabled=True, routerai_api_key="test")
        settings.start()
        self.addCleanup(settings.stop)

    def test_wav_uses_actual_samples_even_for_streaming_header(self):
        stream = io.BytesIO()
        with wave.open(stream, "wb") as track:
            track.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            track.writeframes(bytes(RATE))
        data = bytearray(stream.getvalue())
        data[40:44] = (2**31 - 2).to_bytes(4, "little")

        def speak(request):
            body = json.loads(request.content)
            self.assertEqual(body["input"], self.pages[0].text)
            self.assertEqual(body["response_format"], "wav")
            self.assertEqual(body["model"], "qwen/qwen-audio-3.1-tts-flash")
            return httpx.Response(200, content=bytes(data))

        with httpx.Client(transport=httpx.MockTransport(speak)) as client:
            self.assertEqual(len(synthesize(client, self.pages[0].text)), RATE)

    def test_video_button_preserves_gift_action_and_can_be_disabled(self):
        markup = _book_buttons(str(self.oid), gift=True)
        rows = json.loads(markup["reply_markup"])["inline_keyboard"]
        self.assertEqual(rows[0][0]["callback_data"], f"video:{self.oid}")
        self.assertIn("web_app", rows[1][0])
        with patch.object(get_settings(), "book_video_enabled", False):
            self.assertEqual(_book_buttons(str(self.oid)), {})

    def test_retry_reuses_finished_audio_then_resends_cached_movie(self):
        store = {}

        def read(key):
            if key not in store:
                raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
            return store[key]

        def render(pages, illustration, narration):
            return b"mp4" + b"".join(narration(page) for page in pages)

        with (
            patch("app.worker.video.download_bytes", side_effect=read),
            patch("app.worker.video.upload_bytes", side_effect=lambda data, key, mime: store.update({key: data})),
            patch("app.worker.video.synthesize", side_effect=[b"one", TimeoutError(), b"two"]) as tts,
            patch("app.worker.video.render_video", side_effect=render) as renderer,
        ):
            with self.assertRaises(TimeoutError):
                video_for_book(self.oid, self.pages)
            for _ in range(2):
                self.assertEqual(video_for_book(self.oid, self.pages), b"mp4onetwo")
            self.assertEqual(tts.call_count, 3)
            self.assertEqual(renderer.call_count, 2)

    def test_worker_rechecks_owner_and_delivers_only_to_owner(self):
        order = SimpleNamespace(telegram_user_id=42, status=OrderStatus.done,
                                story_json={"pages": [page.model_dump() for page in self.pages]})
        with (
            patch("app.worker.video.Redis.from_url") as redis,
            patch("app.worker.video.SyncSession") as sessions,
            patch("app.worker.video.video_for_book", return_value=b"movie") as video,
            patch("app.worker.video.deliver_file", return_value=SimpleNamespace(ok=True)) as send,
        ):
            sessions.return_value.__enter__.return_value.get.return_value = order
            lock = redis.return_value.__enter__.return_value.lock.return_value
            lock.acquire.side_effect = [False, True, True]
            deliver_video(str(self.oid), 42)
            deliver_video(str(self.oid), 7)
            video.assert_not_called()
            deliver_video(str(self.oid), 42)
            video.assert_called_once_with(self.oid, self.pages)
            send.assert_awaited_once()
            self.assertEqual(send.await_args.kwargs["chat_id"], 42)
            self.assertEqual(send.await_args.kwargs["content"], b"movie")

    @unittest.skipUnless(shutil.which("ffmpeg"), "requires ffmpeg")
    def test_encode_two_pages_offline(self):
        movie = render_video(self.pages, demo_image, lambda page: bytes(RATE * page.page))
        self.assertEqual(movie[4:8], b"ftyp")
        self.assertLess(movie.index(b"moov"), movie.index(b"mdat"))
        # Decode to one byte per frame. Two turns with 1.5 s speech + 1.4 s pauses.
        frames = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", "pipe:0", "-an", "-vf", "scale=1:1",
             "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"],
            input=movie, stdout=subprocess.PIPE, check=True, timeout=15,
        )
        self.assertAlmostEqual(len(frames.stdout), 29, delta=1)


class VideoCallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_owners_finished_book_can_be_queued(self):
        oid = uuid.uuid4()
        callback = SimpleNamespace(data="video:bad", from_user=SimpleNamespace(id=42), answer=AsyncMock())
        order = SimpleNamespace(status=OrderStatus.done, story_json={"pages": [{"page": 1}]})
        with (
            patch.multiple(get_settings(), book_video_enabled=True, routerai_api_key="test"),
            patch("bot.main.SessionLocal", return_value=AsyncMock()),
            patch("bot.main.get_order_for_user", side_effect=[None, order]) as lookup,
            patch("bot.main.enqueue_video", return_value=True) as enqueue,
        ):
            await on_book_video(callback)
            lookup.assert_not_called()
            callback.data = f"video:{oid}"
            await on_book_video(callback)
            enqueue.assert_not_called()
            self.assertEqual(lookup.await_args.args[1:], (oid, 42))
            await on_book_video(callback)
            enqueue.assert_called_once_with(oid, 42)
            self.assertEqual(callback.answer.await_count, 3)
