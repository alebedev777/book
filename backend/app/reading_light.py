"""A moving highlight for a page of text, timed from the narration's audible spans."""

import re
from array import array
from itertools import groupby

from PIL import Image, ImageDraw, ImageFont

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
    return [positions[tick] for tick in timeline]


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


class ReadingLight:
    """Pre-render both inks once. A feathered mask travels along the typeset lines."""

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
        self.lit = self.base.copy()
        dark_paper = ink[0] > paper[0]
        accent = (255, 209, 113) if dark_paper else (142, 59, 12)
        normal = ImageDraw.Draw(self.base)
        highlight = ImageDraw.Draw(self.lit)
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
            highlight.text(position, line, accent, font, anchor="lm", stroke_width=1)
            self.lines.append((left, top, length))
            top += step

        self.radius = points * 4
        self.mask = Image.new("L", (self.radius * 2, step))
        brush = ImageDraw.Draw(self.mask)
        for x in range(self.radius * 2):
            strength = (1 - ((x - self.radius) / self.radius) ** 2) ** 2
            brush.line((x, 0, x, step), fill=round(255 * strength))
        self.step = step

    def frame(self, progress: float) -> Image.Image:
        if not 0 < progress < 1:
            return self.base
        center = round(progress * self.length)
        opacity = min(1.0, progress * 12, (1 - progress) * 12)
        mask = self.mask if opacity == 1 else self.mask.point(lambda value: value * opacity)
        result = self.base.copy()
        for left, top, length in self.lines:
            start = max(0, center - self.radius)
            end = min(length, center + self.radius)
            if start < end:
                box = (left + start, top, left + end, top + self.step)
                offset = start - center + self.radius
                strip = mask.crop((offset, 0, offset + end - start, self.step))
                result.paste(self.lit.crop(box), box, strip)
            center -= length
        return result
