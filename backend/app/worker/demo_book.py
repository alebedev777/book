import io

from PIL import Image, ImageDraw

from app.schemas import StoryBook, StoryPage


def demo_story(child_name: str, page_count: int) -> StoryBook:
    hero = child_name[:1].upper() + "ушка" if child_name else "Герой"
    pages = [
        StoryPage(
            page=i + 1,
            text=f"Жил-был {hero}. В этот день он учился важному уроку — шаг за шагом, стр. {i + 1}.",
            illustration_scene=f"A child exploring a sunny meadow, page {i + 1}, whimsical storybook scene",
        )
        for i in range(page_count)
    ]
    return StoryBook(title="Камешек у двери", hero_name=hero, pages=pages)


def demo_image(page: int) -> bytes:
    img = Image.new("RGB", (512, 512), color=(240, 248, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((156, 120, 356, 320), fill=(255, 220, 180))
    if page >= 0:
        draw.text((200, 400), f"Page {page}", fill=(50, 50, 80))
    else:
        img = Image.new("RGB", (1536, 1024), "#a5d6e0" if page == -4 else "#edbf92")
        draw = ImageDraw.Draw(img)
        draw.ellipse((250, 160, 470, 380), fill="#fff3cf")
        draw.ellipse((-380, 520, 1950, 1700), fill="#638e79")
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()
