from app.generation.media.image_transport import request_image
from app.observability import observe
from app.generation.llm.prompts import compile_text
from app.schemas import CastMember
from app.generation.media.vision import describe_child_from_photo

__all__ = [
    "describe_child_from_photo",
    "generate_cast_reference",
    "generate_cover_image",
    "generate_hero_reference",
    "generate_page_image",
    "select_references",
]


@observe(name="hero_reference")
def generate_hero_reference(
    *,
    style_prompt: str,
    character_bible: str,
    photo_reference: bytes,
    child_age: int | None = None,
    size: str = "1024x1024",
) -> bytes:
    age = child_age if child_age else 5
    prompt = (
        f"{style_prompt}. "
        "Children's storybook character reference sheet: one child, full length, standing on a simple ground, "
        "feet included, plain soft background, no room and no story action. "
        "Not a bust, not a close-up, not a portrait crop. "
        "Gentle off-camera gaze — not a selfie, not looking into the lens. "
        f"MANDATORY AGE: draw a child who is {age} years old. "
        "If under 7: preschool proportions, large head, short body, round cheeks, small hands. "
        "Not a teenager, not an adult. "
        f"Character: {character_bible or 'a friendly child hero'}. "
        "Match facial features, hair, eyes and skin tone. Choose simple everyday clothing. "
        "Ignore the reference outfit and accessories. "
        "Do not copy the photo's crop, pose, or background. "
        "No text, no watermark, wholesome, child-safe."
    )
    return request_image(prompt, stage="portrait", references=[photo_reference], size=size)


def _cast_age_line(member: CastMember, child_age: int) -> str:
    if member.kind == "animal":
        return "This is the animal named in the description, not a person and not a human child."
    if member.kind == "adult":
        return "This person is an adult, with adult proportions. Not a child."
    return (
        f"Draw the age named in the description. If none is named, this child is {child_age} years old. "
        "If under 7: preschool proportions, large head, short body, round cheeks, small hands."
    )


@observe(name="cast_reference")
def generate_cast_reference(
    member: CastMember,
    *,
    style_prompt: str,
    child_age: int | None = None,
    photo_reference: bytes | None = None,
    size: str = "1024x1024",
) -> bytes:
    age = child_age if child_age else 5
    prompt = (
        f"{style_prompt}. "
        "Children's storybook character reference sheet: one figure, full length, standing on a simple ground, "
        "feet included, plain soft background, no room, no story action, no other people. "
        "Not a bust, not a close-up, not a portrait crop. "
        "Gentle off-camera gaze. This sheet is likeness only. "
        f"{_cast_age_line(member, age)} "
        f"{member.name}, {member.who}. {member.look} "
        "No text, no watermark, wholesome, child-safe."
    )
    if photo_reference:
        prompt += " Match the person or pet in the attached photo; preserve recognizable features, not the pose or background."
    return request_image(prompt, stage="portrait", references=[photo_reference] if photo_reference else [], size=size)


def select_references(
    cast: list[CastMember],
    in_frame: list[str],
    sheets: dict[str, bytes],
) -> tuple[str, list[bytes]]:
    """Текст и листы только тех, кто стоит в этом кадре, в одном порядке."""
    by_id = {member.id: member for member in cast}
    lines: list[str] = []
    images: list[bytes] = []
    for member_id in in_frame:
        member = by_id.get(member_id)
        if member is None or not member.on_stage:
            continue
        sheet = sheets.get(member.id)
        if sheet is None:
            lines.append(
                f"- {member.name} ({member.who}, {member.kind}). No sheet. Draw once from this description: {member.look}"
            )
            continue
        images.append(sheet)
        lines.append(
            f"{len(images)}. {member.name} ({member.who}, {member.kind}). "
            f"Attached image {len(images)} is this person and no one else. "
            f"Match face, hair, body, and clothes only. {member.look}"
        )
    if not lines:
        return "Only the people the scene names. Do not add anyone else.", []
    return "\n".join(lines), images


@observe(name="cover_image")
def generate_cover_image(
    *,
    style_prompt: str,
    references: list[bytes],
    child_age: int | None = None,
    scene: str = "",
    camera: str = "",
    likeness: str = "",
    palette: str = "",
    props: str = "",
    size: str = "1024x1024",
) -> bytes:
    age = child_age if child_age else 5
    prompt = compile_text(
        "image_cover",
        style=style_prompt,
        age=str(age),
        props=props or "the objects named in the scene",
        palette=palette or "a warm harmonious storybook palette",
        camera=camera.strip() or "A viewpoint that shows this story's turn, not a portrait.",
        likeness=likeness or "Only the people named in the scene.",
        scene=(scene or "the hero in the world of the story").strip(),
    )
    return request_image(
        prompt,
        references=references,
        aspect_ratio="3:4",
        size=size,
    )


@observe(name="page_image")
def generate_page_image(
    *,
    style_prompt: str,
    illustration_scene: str,
    references: list[bytes],
    child_age: int | None = None,
    camera: str = "",
    likeness: str = "",
    palette: str = "",
    light: str = "",
    prop_state: str = "",
    props: str = "",
    setting: str = "",
    panorama: bool = False,
    size: str = "1024x1024",
) -> bytes:
    age = child_age if child_age else 5
    prompt = compile_text(
        "image_page",
        style=style_prompt,
        scene=(illustration_scene or "").strip(),
        age=str(age),
        camera=camera.strip() or "A viewpoint inside this moment, wide enough to read the action. Not a portrait.",
        likeness=likeness or "Only the people named in the scene.",
        palette=palette or "a warm harmonious storybook palette",
        light=light or "soft daylight",
        prop_state=prop_state or "as described in the scene",
        props=props or "the objects named in the scene",
        setting=setting or "the location described in the scene",
    )
    if panorama:
        prompt += (
            " This is an extra wordless panoramic double-page spread. One continuous landscape, "
            "no text, symbols, page numbers, panels or borders. Change the viewpoint to a wide "
            "overhead establishing shot. Show the world beyond the previous frame, with small "
            "discoverable details related to the action. Keep all faces and important objects "
            "outside the central 15 percent (book fold) and away from the outer edges."
        )
        return request_image(prompt, references=references, aspect_ratio="3:2",
                              size="1536x1024", stage="panorama")
    return request_image(prompt, references=references, size=size)
