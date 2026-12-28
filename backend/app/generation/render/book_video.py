"""Narrate finished pages and render a portrait MP4 with sample-based timing."""

import io
import subprocess
import tempfile
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import Timer

import httpx
from PIL import Image, ImageOps

from app.config import get_settings
from app.generation.render.pdf_builder import book_colors
from app.generation.render.reading_light import ReadingLight, speech_progress
from app.schemas import StoryPage

MODEL = "qwen/qwen-audio-3.1-tts-flash"
SPEECH_URL = "https://routerai.ru/api/v1/audio/speech"
RATE = 24_000
WIDTH, HEIGHT = 720, 1280
FPS = 30
LEAD_IN = 0.2
TAIL = 0.5
MAX_VIDEO_BYTES = 49_000_000


def synthesize(client: httpx.Client, text: str) -> bytes:
    settings = get_settings()
    if not settings.narration_key:
        raise RuntimeError("RouterAI API key missing")
    response = client.post(
        SPEECH_URL,
        headers={"Authorization": f"Bearer {settings.narration_key}"},
        json={
            "model": MODEL,
            "voice": settings.book_video_voice,
            "input": text,
            "response_format": "wav",
        },
    )
    response.raise_for_status()
    # Streaming WAV headers can declare a placeholder length. Count actual samples.
    with wave.open(io.BytesIO(response.content)) as audio:
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, RATE):
            raise ValueError("Unexpected speech format")
        pcm = audio.readframes(audio.getnframes())
    if not pcm or len(pcm) % 2:
        raise ValueError("Empty or truncated speech")
    return pcm


@dataclass
class _VideoPage:
    picture: bytes
    text: ReadingLight | None
    progress: list[float]
    end_frame: int


def _prepare_page(image: bytes, text: str, speech: bytes, track: wave.Wave_write) -> _VideoPage:
    paper, ink = book_colors(image)
    picture = Image.new("RGB", (WIDTH, WIDTH), paper)
    with Image.open(io.BytesIO(image)) as source:
        fit = ImageOps.contain(source.convert("RGB"), picture.size)
        picture.paste(fit, ((WIDTH - fit.width) // 2, (WIDTH - fit.height) // 2))
    caption = ReadingLight(text, (WIDTH, HEIGHT - WIDTH), paper, ink)
    track.writeframes(bytes(round(RATE * LEAD_IN) * 2))
    track.writeframes(speech)
    track.writeframes(bytes(round(RATE * TAIL) * 2))
    # Round cumulative time so fractional frames never accumulate across pages.
    end_frame = round(track.getnframes() * FPS / RATE)
    progress = speech_progress(speech, RATE, FPS, caption.breaks)
    return _VideoPage(picture.tobytes(), caption, progress, end_frame)


def _encode(folder: Path, scenes: list[_VideoPage]) -> None:
    command = [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS), "-i", "pipe:0", "-i", "speech.wav",
        "-c:v", "libx264", "-threads", "2", "-tune", "stillimage", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", "book.mp4",
    ]
    with subprocess.Popen(command, cwd=folder, stdin=subprocess.PIPE) as encoder:
        # Include time spent feeding stdin in the limit if the encoder stalls.
        timeout = Timer(300, encoder.kill)
        timeout.start()
        try:
            start = 0
            with encoder.stdin as stream:
                for scene in scenes:
                    speech_start = start + round(LEAD_IN * FPS)
                    for frame in range(start, scene.end_frame):
                        index = frame - speech_start
                        progress = scene.progress[index] if 0 <= index < len(scene.progress) else 0
                        stream.write(scene.picture)
                        if scene.text:
                            stream.write(scene.text.frame(progress).tobytes())
                    start = scene.end_frame
            if encoder.wait():
                raise subprocess.CalledProcessError(encoder.returncode, command)
        finally:
            timeout.cancel()


def render_video(
    pages: list[StoryPage],
    illustration: Callable[[int], bytes],
    narration: Callable[[StoryPage], bytes],
    spreads: dict[int, bytes] | None = None,
) -> bytes:
    if not pages or any(not page.text.strip() for page in pages):
        raise ValueError("Missing story text")
    with tempfile.TemporaryDirectory(prefix="book-video-") as directory:
        folder = Path(directory)
        with wave.open(str(folder / "speech.wav"), "wb") as track:
            track.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            scenes = []
            for page in pages:
                scenes.append(_prepare_page(illustration(page.page), page.text, narration(page), track))
                if spreads and page.page in spreads:
                    # Silent viewing pause. This scene does not have a caption or a voice request.
                    data = spreads[page.page]
                    paper, _ = book_colors(data)
                    picture = Image.new("RGB", (WIDTH, HEIGHT), paper)
                    with Image.open(io.BytesIO(data)) as source:
                        fit = ImageOps.contain(source.convert("RGB"), picture.size)
                        picture.paste(fit, ((WIDTH - fit.width) // 2, (HEIGHT - fit.height) // 2))
                    track.writeframes(bytes(3 * RATE * 2))
                    scenes.append(_VideoPage(picture.tobytes(), None, [], round(track.getnframes() * FPS / RATE)))
        _encode(folder, scenes)
        output = folder / "book.mp4"
        if output.stat().st_size > MAX_VIDEO_BYTES:
            raise ValueError("Video exceeds Telegram upload limit")
        return output.read_bytes()
