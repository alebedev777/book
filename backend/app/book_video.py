"""Narrate finished pages and render a portrait MP4 with sample-based timing."""

import io
import subprocess
import tempfile
import wave
from collections.abc import Callable
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.config import get_settings
from app.pdf_builder import book_colors
from app.schemas import StoryPage

MODEL = "qwen/qwen-audio-3.1-tts-flash"
SPEECH_URL = "https://routerai.ru/api/v1/audio/speech"
RATE = 24_000
BYTES_PER_SECOND = RATE * 2
WIDTH, HEIGHT = 720, 1280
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


def _lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> str:
    lines = []
    line = ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if line and draw.textlength(candidate, font=font) > WIDTH - 88:
            lines.append(line)
            line = word
        else:
            line = candidate
    lines.append(line)
    return "\n".join(lines)


def _frame(image: bytes, text: str, destination: Path) -> None:
    paper, ink = book_colors(image)
    frame = Image.new("RGB", (WIDTH, HEIGHT), paper)
    with Image.open(io.BytesIO(image)) as source:
        picture = ImageOps.contain(source.convert("RGB"), (WIDTH, WIDTH))
    frame.paste(picture, ((WIDTH - picture.width) // 2, (WIDTH - picture.height) // 2))
    draw = ImageDraw.Draw(frame)
    font_path = get_settings().shared_dir / "fonts" / "Literata-Regular.ttf"
    for size in range(38, 15, -1):
        font = ImageFont.truetype(str(font_path), size)
        lines = _lines(draw, text, font)
        spacing = size // 3
        left, top, right, bottom = draw.multiline_textbbox((0, 0), lines, font, spacing=spacing)
        if bottom - top <= HEIGHT - WIDTH - 100 and right - left <= WIDTH - 80:
            position = ((WIDTH - right + left) // 2, (HEIGHT + WIDTH - bottom - top) // 2)
            draw.multiline_text(position, lines, ink, font, spacing=spacing, align="center")
            frame.save(destination)
            return
    raise ValueError("Page text does not fit the video frame")


def render_video(
    pages: list[StoryPage],
    illustration: Callable[[int], bytes],
    narration: Callable[[StoryPage], bytes],
) -> bytes:
    if not pages or any(not page.text.strip() for page in pages):
        raise ValueError("Missing story text")
    with tempfile.TemporaryDirectory(prefix="book-video-") as directory:
        folder = Path(directory)
        playlist = []
        with wave.open(str(folder / "speech.wav"), "wb") as track:
            track.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            for index, page in enumerate(pages):
                filename = f"frame-{index}.png"
                _frame(illustration(page.page), page.text, folder / filename)
                speech = narration(page)
                # A short pause on either side keeps the page turn between sentences.
                chunk = bytes(BYTES_PER_SECOND // 5) + speech + bytes(BYTES_PER_SECOND // 2)
                track.writeframes(chunk)
                playlist.extend([f"file '{filename}'", f"duration {len(chunk) / BYTES_PER_SECOND:.7f}"])
            duration = track.getnframes() / RATE
        # The concat demuxer needs a final timestamp to hold the last still.
        playlist.append(f"file '{filename}'")
        (folder / "frames.txt").write_text("\n".join(playlist) + "\n")
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-loglevel", "error", "-f", "concat", "-i", "frames.txt",
                "-i", "speech.wav", "-t", str(duration), "-vf", "fps=10", "-c:v", "libx264", "-threads", "2",
                "-tune", "stillimage", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", "book.mp4",
            ],
            cwd=folder, check=True, timeout=300,
        )
        output = folder / "book.mp4"
        if output.stat().st_size > MAX_VIDEO_BYTES:
            raise ValueError("Video exceeds Telegram upload limit")
        return output.read_bytes()
