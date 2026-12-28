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
from PIL import ImageChops

from app.generation.render.book_video import FPS, RATE, render_video, synthesize
from app.telegram.notify import _book_buttons
from app.config import get_settings
from app.models import OrderStatus
from app.generation.render.reading_light import ReadingLight, speech_progress
from app.schemas import StoryPage
from app.worker.demo_book import demo_image
from app.worker.video import deliver_video, video_for_book
from app.worker.video_queue import enqueue_video
from bot.handlers.books import on_book_video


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
            self.assertEqual(body["voice"], get_settings().book_video_voice)
            self.assertEqual(body["model"], "qwen/qwen-audio-3.1-tts-flash")
            return httpx.Response(200, content=bytes(data))

        with httpx.Client(transport=httpx.MockTransport(speak)) as client:
            self.assertEqual(len(synthesize(client, self.pages[0].text)), RATE)

    def test_reading_light_waits_at_punctuation_and_skips_silence(self):
        syllable = b"\x00\x10" * (RATE // 2)
        silence = bytes(RATE // 2)
        pcm = silence + syllable + silence + syllable + silence
        progress = speech_progress(pcm, RATE, FPS, [0.45])
        # Check the middle of each pause, allowing the motion to ease at its edges.
        self.assertEqual(progress[round(0.1 * FPS)], 0.0)
        middle = round(0.875 * FPS)
        self.assertEqual(progress[middle - 1:middle + 2], [0.45] * 3)
        self.assertEqual(progress[round(1.65 * FPS)], 1.0)
        approach = progress[round(0.7 * FPS)] - progress[round(0.7 * FPS) - 1]
        self.assertLess(approach, progress[round(0.5 * FPS)] - progress[round(0.5 * FPS) - 1])
        self.assertEqual(progress, sorted(progress))
        self.assertEqual(speech_progress(silence, RATE, FPS, []), [])

    def test_highlight_moves_between_lines_without_moving_text(self):
        caption = ReadingLight(
            "На площадке было тихо. За дверями лифта кто-то еле слышно напевал.",
            (720, 560), (246, 241, 232), (44, 36, 28),
        )
        base = caption.frame(0)
        first = ImageChops.difference(base, caption.frame(0.1)).getbbox()
        last = ImageChops.difference(base, caption.frame(0.9)).getbbox()
        self.assertLess(first[3], last[1])
        self.assertEqual(caption.frame(1), base)

    def test_previous_static_video_reuses_audio_and_builds_new_frames(self):
        def read(key):
            if key.endswith(("/book.mp4", "/book-highlight-v1.mp4")):
                return b"static"
            if key.endswith(".pcm"):
                return b"cached voice"
            return None

        def render(pages, illustration, narration):
            self.assertEqual(narration(pages[0]), b"cached voice")
            return b"animated"

        with (
            patch("app.worker.video._cached", side_effect=read),
            patch("app.worker.video.upload_bytes"),
            patch("app.worker.video.render_video", side_effect=render),
            patch("app.worker.video.synthesize") as tts,
        ):
            self.assertEqual(video_for_book(self.oid, self.pages), b"animated")
            tts.assert_not_called()

    def test_video_button_preserves_gift_action_and_can_be_disabled(self):
        markup = _book_buttons(str(self.oid), gift=True)
        rows = json.loads(markup["reply_markup"])["inline_keyboard"]
        self.assertIn(f"video={self.oid}", rows[0][0]["web_app"]["url"])
        self.assertIn(f"print={self.oid}", rows[1][0]["web_app"]["url"])
        self.assertEqual(len(rows), 3)
        self.assertIn("web_app", rows[1][0])
        with patch.object(get_settings(), "book_video_enabled", False):
            self.assertIn("print=", _book_buttons(str(self.oid))["reply_markup"])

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
        order = SimpleNamespace(telegram_user_id=42, status=OrderStatus.done, video_state="reserved", video_balance=0, source="free",
                                story_json={"pages": [page.model_dump() for page in self.pages]})
        with (
            patch("app.worker.video.Redis.from_url") as redis,
            patch("app.worker.video.SyncSession") as sessions,
            patch("app.worker.video.video_for_book", return_value=b"movie") as video,
            patch("app.worker.video.deliver_file", return_value=SimpleNamespace(ok=True)) as send,
            patch("app.worker.video.api_call", return_value={"ok": True}) as activity,
            patch("app.worker.video.delete_message") as remove,
            patch("app.worker.video.send_text_sync") as error,
        ):
            sessions.return_value.__enter__.return_value.get.return_value = order
            lock = redis.return_value.__enter__.return_value.lock.return_value
            lock.acquire.side_effect = [False, True, True]
            deliver_video(str(self.oid), 42)
            deliver_video(str(self.oid), 7)
            video.assert_not_called()
            activity.assert_not_awaited()
            deliver_video(str(self.oid), 42, 123)
            video.assert_called_once_with(self.oid, self.pages, ())
            activity.assert_awaited_once_with("sendChatAction", {"chat_id": 42, "action": "upload_video"}, timeout=3)
            send.assert_awaited_once()
            self.assertEqual(send.await_args.kwargs["chat_id"], 42)
            self.assertEqual(send.await_args.kwargs["content"], b"movie")
            remove.assert_awaited_once_with(42, 123)
            error.assert_not_called()

    def test_video_failure_clears_status_and_allows_retry(self):
        order = SimpleNamespace(telegram_user_id=42, status=OrderStatus.done, video_state="reserved", video_balance=0, source="free",
                                story_json={"pages": [page.model_dump() for page in self.pages]})
        with (
            patch("app.worker.video.Redis.from_url") as redis,
            patch("app.worker.video.SyncSession") as sessions,
            patch("app.worker.video.api_call", return_value={"ok": False}),
            patch("app.worker.video.video_for_book", side_effect=TimeoutError()),
            patch("app.worker.video.delete_message") as remove,
            patch("app.worker.video.send_text_sync") as error,
            self.assertLogs("app.worker.video", level="ERROR"),
        ):
            sessions.return_value.__enter__.return_value.get.return_value = order
            deliver_video(str(self.oid), 42, 123)
            error.assert_called_once()
            self.assertEqual(order.video_balance, 1)
            self.assertIsNone(order.video_state)
            remove.assert_awaited_once_with(42, 123)
            redis.return_value.__enter__.return_value.delete.assert_called_once_with(f"book-video:{self.oid}:requested")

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
        self.assertAlmostEqual(len(frames.stdout), round(FPS * 2.9), delta=1)


class VideoCallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_silent_status_even_when_tapped_twice(self):
        oid = uuid.uuid4()
        with (
            patch("redis.asyncio.Redis.from_url") as redis,
            patch("app.worker.video_queue.api_call", return_value={"ok": True, "result": {"message_id": 123}}) as status,
            patch("app.worker.celery_app.celery_app.send_task") as queue,
        ):
            redis.return_value.__aenter__.return_value.set = AsyncMock(side_effect=[True, False])
            self.assertTrue(await enqueue_video(oid, 42))
            self.assertFalse(await enqueue_video(oid, 42))
            status.assert_awaited_once()
            method, body = status.await_args.args
            self.assertEqual(method, "sendMessage")
            self.assertEqual(body["chat_id"], 42)
            self.assertTrue(body["disable_notification"])
            queue.assert_called_once_with("app.worker.tasks.send_video_task", args=[str(oid), 42, 123], retry=False)

    async def test_queue_failure_removes_wait_message(self):
        oid = uuid.uuid4()
        with (
            patch("redis.asyncio.Redis.from_url") as redis,
            patch("app.worker.video_queue.api_call", return_value={"ok": True, "result": {"message_id": 123}}),
            patch("app.worker.celery_app.celery_app.send_task", side_effect=ConnectionError()),
            patch("app.worker.video_queue.delete_message") as remove,
        ):
            client = redis.return_value.__aenter__.return_value
            client.set = AsyncMock(return_value=True)
            client.delete = AsyncMock()
            with self.assertRaises(ConnectionError):
                await enqueue_video(oid, 42)
            client.delete.assert_awaited_once_with(f"book-video:{oid}:requested")
            remove.assert_awaited_once_with(42, 123)

    async def test_only_owner_can_open_video_and_must_confirm_before_spending(self):
        oid = uuid.uuid4()
        callback = SimpleNamespace(message=AsyncMock(), data="video:bad", from_user=SimpleNamespace(id=42), answer=AsyncMock())
        order = SimpleNamespace(status=OrderStatus.done, story_json={"pages": [{"page": 1}]})
        with (
            patch.multiple(get_settings(), book_video_enabled=True, routerai_api_key="test"),
            patch("bot.handlers.books.SessionLocal", return_value=AsyncMock()),
            patch("bot.handlers.books.get_order_for_user", side_effect=[None, order]) as lookup,
            patch("app.worker.video_queue.enqueue_video", return_value=True) as enqueue,
        ):
            await on_book_video(callback)
            lookup.assert_not_called()
            callback.data = f"video:{oid}"
            await on_book_video(callback)
            enqueue.assert_not_called()
            self.assertEqual(lookup.await_args.args[1:], (oid, 42))
            await on_book_video(callback)
            enqueue.assert_not_called()
            callback.message.answer.assert_awaited_once()
            self.assertEqual(callback.answer.await_count, 3)
