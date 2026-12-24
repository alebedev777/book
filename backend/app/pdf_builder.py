import io
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from app.config import get_settings
from app.schemas import StoryBook, StoryPage

_FALLBACK_PAPER = (246, 241, 232)
_DARK_INK = (44, 36, 28)
_LIGHT_INK = (255, 250, 243)
_FONTS_READY = False
_TEXT_WIDTH = 13.6 * cm


def _ensure_fonts() -> None:
    global _FONTS_READY
    if _FONTS_READY:
        return
    fonts = get_settings().shared_dir / "fonts"
    pdfmetrics.registerFont(TTFont("BookSerif", str(fonts / "Literata-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("BookSerifBold", str(fonts / "Literata-Bold.ttf")))
    _FONTS_READY = True


def build_pdf(
    *,
    book: StoryBook,
    page_images: list[bytes],
    cover_image: bytes | None = None,
    panoramas: dict[int, bytes] | None = None,
    printing: bool = False,
) -> bytes:
    if panoramas is not None and (len(book.pages) != 10 or set(panoramas) != {4, 8}):
        raise ValueError("incomplete_spreads")
    if len(page_images) != len(book.pages):
        raise ValueError("page_image_mismatch")

    _ensure_fonts()
    paper, ink = map(_hex, book_colors(cover_image))
    buf = io.BytesIO()
    width, height = A4
    pdf = canvas.Canvas(buf, pagesize=A4)
    pdf.setTitle(book.title)

    if cover_image:
        _draw_cover(pdf, book, cover_image, width, height, paper, ink)
        pdf.showPage()

    for page, image in zip(book.pages, page_images, strict=True):
        _draw_story_page(pdf, page, image, width, height, paper, ink)
        pdf.showPage()

        if panoramas and page.page in panoramas:
            _draw_spread(pdf, panoramas[page.page], printing)
    if printing:
        _fill(pdf, width, height, paper)
        pdf.setFillColor(ink)
        pdf.setFont("BookSerif", 14)
        pdf.drawCentredString(width / 2, height / 2, "Эта книга принадлежит")
        pdf.line(width * .25, height / 2 - 48, width * .75, height / 2 - 48)
        pdf.showPage()
        # Pad a short or legacy booklet to a multiple of four.
        while (pdf.getPageNumber() - 1) % 4:
            pdf.showPage()
    pdf.save()
    return buf.getvalue()


def _luminance(rgb: tuple[int, int, int]) -> float:
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def _mix(left: tuple[int, int, int], right: tuple[int, int, int], toward_right: float) -> tuple[int, int, int]:
    keep = 1 - toward_right
    return tuple(int(left[i] * keep + right[i] * toward_right) for i in range(3))  # type: ignore[return-value]


def _hex(rgb: tuple[int, int, int]) -> HexColor:
    return HexColor("#%02x%02x%02x" % rgb)


def book_colors(cover: bytes | None) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """One ground for the whole book, taken from the top edge of the cover."""
    paper = _FALLBACK_PAPER
    ink = _DARK_INK
    if cover:
        image = Image.open(io.BytesIO(cover)).convert("RGB")
        width, height = image.size
        strip = max(1, int(height * 0.08))
        pixels = list(image.crop((0, 0, width, strip)).getdata())
        count = max(len(pixels), 1)
        sampled = (
            sum(pixel[0] for pixel in pixels) // count,
            sum(pixel[1] for pixel in pixels) // count,
            sum(pixel[2] for pixel in pixels) // count,
        )
        muted = _mix(sampled, _FALLBACK_PAPER, 0.55)
        luminosity = _luminance(muted)
        if luminosity >= 168:
            paper, ink = muted, _DARK_INK
        elif luminosity <= 95:
            paper, ink = muted, _LIGHT_INK
    return paper, ink


def _fill(pdf: canvas.Canvas, width: float, height: float, color: HexColor) -> None:
    pdf.setFillColor(color)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)


def _column(page_width: float, text_width: float = _TEXT_WIDTH) -> tuple[float, float]:
    return (page_width - text_width) / 2, text_width


def _fit_paragraph(
    text: str,
    *,
    font: str,
    size: float,
    max_width: float,
    max_height: float,
    color: HexColor,
    align: int,
    leading: float,
) -> tuple[Paragraph, float]:
    current = size
    while current >= 9:
        paragraph = _paragraph(text, font=font, size=current, color=color, align=align, leading=leading)
        _, used = paragraph.wrap(max_width, max_height)
        if used <= max_height:
            return paragraph, used
        current -= 0.5
    paragraph = _paragraph(text, font=font, size=9, color=color, align=align, leading=leading)
    _, used = paragraph.wrap(max_width, max_height + 800)
    return paragraph, used


def _paragraph(
    text: str,
    *,
    font: str,
    size: float,
    color: HexColor,
    align: int,
    leading: float,
) -> Paragraph:
    style = ParagraphStyle(
        name=f"{font}-{size}-{align}-{leading}",
        fontName=font,
        fontSize=size,
        leading=size * leading,
        textColor=color,
        alignment=align,
    )
    return Paragraph(escape(text), style)


def _draw_image(
    pdf: canvas.Canvas,
    data: bytes,
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    image = Image.open(io.BytesIO(data)).convert("RGB")
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    pdf.drawImage(
        ImageReader(buf),
        x,
        y,
        width=width,
        height=height,
        preserveAspectRatio=True,
        anchor="c",
    )


def _draw_cover(
    pdf: canvas.Canvas,
    book: StoryBook,
    image: bytes,
    width: float,
    height: float,
    paper: HexColor,
    ink: HexColor,
) -> None:
    _fill(pdf, width, height, paper)
    text_x, text_width = _column(width, 16 * cm)
    title, title_h = _fit_paragraph(
        book.title,
        font="BookSerifBold",
        size=32,
        max_width=text_width,
        max_height=height * 0.22,
        color=ink,
        align=TA_CENTER,
        leading=1.12,
    )
    margin = 1.15 * cm
    band = title_h + 1.25 * cm
    image_top = height - margin - band
    _draw_image(pdf, image, margin, margin, width - 2 * margin, image_top - margin)
    title.drawOn(pdf, text_x, image_top + (band - title_h) / 2)


def _draw_story_page(
    pdf: canvas.Canvas,
    page: StoryPage,
    image: bytes,
    width: float,
    height: float,
    paper: HexColor,
    ink: HexColor,
) -> None:
    _fill(pdf, width, height, paper)
    text_x, text_width = _column(width)
    paragraph, text_h = _fit_paragraph(
        page.text,
        font="BookSerif",
        size=13.5,
        max_width=text_width,
        max_height=height * 0.36,
        color=ink,
        align=TA_LEFT,
        leading=1.55,
    )
    margin_x = 1.2 * cm
    margin_y = 1.05 * cm
    band = max(text_h + 1.4 * cm, height * 0.22)
    image_bottom = margin_y + band
    _draw_image(
        pdf,
        image,
        margin_x,
        image_bottom,
        width - 2 * margin_x,
        height - margin_y - image_bottom,
    )
    paragraph.drawOn(pdf, text_x, margin_y + (band - text_h) / 2)


def _draw_spread(pdf, data: bytes, printing: bool):
    width, height = A4
    reader = ImageReader(io.BytesIO(data))
    w, h = reader.getSize()
    scale = max(2 * width / w, height / h)
    for half in range(2 if printing else 1):
        pdf.setPageSize(A4 if printing else (2 * width, height))
        pdf.drawImage(reader, (2 * width - w * scale) / 2 - width * half,
                      (height - h * scale) / 2, width=w * scale, height=h * scale)
        pdf.showPage()
    pdf.setPageSize(A4)
