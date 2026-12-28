"""A moving highlight for a page of text, timed from the narration's audible spans."""

import re
from array import array
from itertools import groupby

from PIL import Image, ImageChops, ImageDraw, ImageFont

from app.config import get_settings


def speech_progress(
    pcm: bytes, sample_rate: int, fps: int, breaks: list[float],
) -> list[float]:
    """Estimate reading position without word timestamps. Skip sustained quiet runs."""
    samples = array("h", pcm)
    window = sample_rate // fps
    peaks = [max(map(abs, samples[i:i + window])) for i in range(0, len(samples), window)]
    threshold = max(peaks, default=0) * 0.02
    # Only sustained pauses stop the highlight. Keep moving across consonants.
    spoken = 0
    pauses = []
    timeline = []
    for quiet, group in groupby(peaks, key=lambda peak: peak <= threshold):
        length = len(list(group))
        if quiet and length >= 0.14 * fps:
            timeline.extend([spoken] * length)
            if spoken:
                pauses.append(spoken)
        else:
            timeline.extend(range(spoken + 1, spoken + length + 1))
            spoken += length
    if not spoken:
        return []

    # Nearby punctuation helps when the reader slows down at the end of a phrase.
    anchors = [(0, 0.0)]
    for pause in pauses:
        if pause == spoken or not breaks:
            break
        estimate = pause / spoken
        nearest = min(breaks, key=lambda point: abs(point - estimate))
        if nearest > anchors[-1][1] and abs(nearest - estimate) < 0.10:
            anchors.append((pause, nearest))
    anchors.append((spoken, 1.0))
    positions = [0.0]
    for (start, left), (end, right) in zip(anchors, anchors[1:]):
        positions.extend(left + (right - left) * i / (end - start) for i in range(1, end - start + 1))
    # Ease into and out of a pause without shifting the audio timeline.
    path = [positions[tick] for tick in timeline]
    padded = [path[0]] * 2 + path + [path[-1]] * 2
    return [
        (a + 4 * b + 6 * c + 4 * d + e) / 16
        for a, b, c, d, e in zip(padded, padded[1:], padded[2:], padded[3:], padded[4:])
    ]


def _wrap(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines = []
    line = ""
    # Keep short Russian prepositions with the following word.
    words = re.sub(r"\b(в|на|с|к|за|по|о|у|из|от|до|со|во) ", r"\1" + "\u00a0", " ".join(text.split()), flags=re.I)
    for word in words.split(" "):
        candidate = f"{line} {word}".strip()
        if line and font.getlength(candidate) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    lines.append(line)
    return lines


# Colors are ordered from the trailing ink to the center of the highlight.
LIGHT_PAPER = ("#4F4197", "#006669")
DARK_PAPER = ("#C6B9FF", "#84EADA")


def _smoothstep(value: float) -> float:
    x = max(0.0, min(1.0, value))
    return x * x * (3 - 2 * x)


class ReadingLight:
    """Slide a two-tone gradient along stationary glyphs, including across line breaks."""

    def __init__(self, text: str, size: tuple[int, int], paper: tuple, ink: tuple):
        width, height = size
        font_path = get_settings().shared_dir / "fonts" / "Literata-Regular.ttf"
        for points in range(38, 15, -1):
            font = ImageFont.truetype(str(font_path), points)
            lines = _wrap(text, font, width - 88)
            lengths = [round(font.getlength(line)) for line in lines]
            step = round(points * 1.48)
            if step * len(lines) <= height - 76 and max(lengths) <= width - 80:
                break
        else:
            raise ValueError("Page text does not fit the video frame")

        self.base = Image.new("RGB", size, paper)
        self.glyphs = Image.new("L", size)
        normal = ImageDraw.Draw(self.base)
        highlight = ImageDraw.Draw(self.glyphs)
        self.lines = []
        self.length = sum(lengths)
        self.breaks = []
        advance = 0
        top = (height - step * len(lines)) // 2
        for line, length in zip(lines, lengths, strict=True):
            for match in re.finditer(r'[.,!?…:;]+[»”"]?(?=\s|$)', line):
                if advance + length == self.length and match.end() == len(line):
                    continue
                # Center the light over the end of the phrase during its pause.
                boundary = advance + font.getlength(line[:match.start()]) - points
                if 0 < boundary < self.length - points:
                    self.breaks.append(boundary / self.length)
            advance += length
            left = (width - length) // 2
            position = (left, top + step // 2)
            normal.text(position, line, ink, font, anchor="lm")
            highlight.text(position, line, 255, font, anchor="lm", stroke_width=1, stroke_fill=105)
            self.lines.append((left, top, length))
            top += step

        # A longer trailing edge lets the color linger on the words just read.
        self.trail = points * 6
        self.lead = points * 3
        self.step = step
        strip_size = (self.trail + self.lead, step)
        fade = Image.new("L", strip_size)
        tint = Image.new("L", strip_size)
        for x in range(strip_size[0]):
            distance = x - self.trail
            radius = self.trail if distance < 0 else self.lead
            strength = _smoothstep(1 - abs(distance) / radius)
            fade.paste(round(255 * strength), (x, 0, x + 1, step))
            mix = _smoothstep((distance + points * 3) / (points * 3))
            tint.paste(round(255 * mix), (x, 0, x + 1, step))
        tail, center = DARK_PAPER if ink[0] > paper[0] else LIGHT_PAPER
        self.colors = Image.composite(
            Image.new("RGB", strip_size, center), Image.new("RGB", strip_size, tail), tint
        )
        self.fade = fade

    def frame(self, progress: float) -> Image.Image:
        if not 0 < progress < 1:
            return self.base
        center = round(progress * self.length)
        opacity = _smoothstep(min(progress, 1 - progress) * 12)
        fade = self.fade if opacity == 1 else self.fade.point(lambda value: value * opacity)
        result = self.base.copy()
        for left, top, length in self.lines:
            start = max(0, center - self.trail)
            end = min(length, center + self.lead)
            if start < end:
                box = (left + start, top, left + end, top + self.step)
                offset = start - center + self.trail
                strip = (offset, 0, offset + end - start, self.step)
                mask = ImageChops.multiply(self.glyphs.crop(box), fade.crop(strip))
                result.paste(self.colors.crop(strip), box, mask)
            center -= length
        return result
