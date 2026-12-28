#!/usr/bin/env python3
"""Генерация книги локально: только API, результат в output/. Без БД, Celery, MinIO."""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
sys.path.insert(0, str(BACKEND))

# --- тестовые данные по умолчанию ---
DEFAULT_CHILD_NAME = "Герой"
DEFAULT_CHILD_AGE = 10
DEFAULT_DOOR_ID = "feeling"
DEFAULT_THEME_ID = "fear"
DEFAULT_STYLE_ID = "anime"
OUTPUT_DIR = REPO / "output"


def main() -> None:
    parser = argparse.ArgumentParser(description="Сгенерировать книгу в output/")
    parser.add_argument("photo", type=Path)
    parser.add_argument("--name", default=DEFAULT_CHILD_NAME)
    parser.add_argument("--age", type=int, default=DEFAULT_CHILD_AGE)
    parser.add_argument("--door", default=DEFAULT_DOOR_ID)
    parser.add_argument("--theme", default=DEFAULT_THEME_ID, help="id класса внутри двери")
    parser.add_argument("--who", default="", help="parent, grandparent, pet или family")
    parser.add_argument("--scene", choices=["literal", "image"], default="literal")
    parser.add_argument("--style", default=DEFAULT_STYLE_ID)
    parser.add_argument("--pages", type=int, help="число страниц; по умолчанию MVP_PAGES из настроек")
    parser.add_argument("--problem", default="", help="история от клиента")
    parser.add_argument("--register", choices=["life", "wonder"], default="life")
    args = parser.parse_args()

    if not args.photo.is_file():
        sys.exit(f"Фото не найдено: {args.photo}")

    from app.generation.media.art_director import collect_cast, direct_book
    from app.catalog import get_class, get_style_illustration_brief, get_theme_learning_goal
    from app.config import get_settings
    from app.generation.media.image_generator import (
        describe_child_from_photo,
        generate_cast_reference,
        generate_cover_image,
        generate_hero_reference,
        generate_page_image,
        select_references,
    )
    from app.observability import flush_langfuse, observe, order_trace
    from app.generation.render.pdf_builder import build_pdf
    from app.story import StoryQualityError, generate_story

    def _write_json(path: Path, data: object) -> None:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @observe(name="generate_book")
    def _generate_book_local() -> Path:
        print("1/8 Замысел и текст сказки…", flush=True)
        generated = generate_story(
            child_name=args.name,
            child_age=args.age,
            learning_goal=learning_goal,
            theme_id=args.theme,
            page_count=page_count,
            problem=args.problem,
            register=args.register,
            who=args.who,
            scene=args.scene,
            verbose=True,
        )
        book = generated.book
        _write_json(out / "situation.json", generated.situation)
        _write_json(out / "spine.json", generated.spine)
        _write_json(out / "story_review.json", generated.review)
        print(f"   «{book.title}», {len(book.pages)} стр.", flush=True)

        print("2/8 Описание героя по фото…", flush=True)
        character_bible = describe_child_from_photo(photo_bytes, child_age=args.age)
        (out / "character_bible.txt").write_text(character_bible, encoding="utf-8")
        print("3/8 Состав…", flush=True)
        cast = collect_cast(
            book,
            character_bible=character_bible,
            child_age=args.age,
            situation=generated.situation,
        )
        for member in cast:
            mark = "в кадре" if member.on_stage else "за кадром"
            print(f"   {member.name} ({member.id}, {mark})", flush=True)

        print("4/8 Макет книги…", flush=True)
        design = direct_book(
            book,
            character_bible=character_bible,
            style_prompt=style_prompt,
            child_age=args.age,
            situation=generated.situation,
            spine=generated.spine,
        )
        _write_json(out / "design.json", design)
        (out / "story.json").write_text(book.model_dump_json(indent=2), encoding="utf-8")

        print("5/8 Референсы…", flush=True)
        sheets: dict[str, bytes] = {}
        cast_dir = out / "cast"
        cast_dir.mkdir(exist_ok=True)
        for member in book.cast:
            if not member.on_stage:
                continue
            print(f"   {member.name}…", flush=True)
            if member.id == "hero":
                sheet = generate_hero_reference(
                    style_prompt=style_prompt,
                    character_bible=character_bible,
                    photo_reference=photo_bytes,
                    child_age=args.age,
                )
                (out / "hero_reference.jpg").write_bytes(sheet)
            else:
                sheet = generate_cast_reference(
                    member,
                    style_prompt=style_prompt,
                    child_age=args.age,
                )
            (cast_dir / f"{member.id}.jpg").write_bytes(sheet)
            sheets[member.id] = sheet

        print("6/8 Обложка…", flush=True)
        likeness, refs = select_references(book.cast, book.cover_in_frame, sheets)
        cover_bytes = generate_cover_image(
            style_prompt=style_prompt,
            references=refs,
            child_age=args.age,
            scene=book.cover_scene,
            camera=book.cover_camera,
            likeness=likeness,
            palette=book.palette,
            props=book.props,
        )
        (out / "cover.jpg").write_bytes(cover_bytes)

        print("7/8 Страницы…", flush=True)
        page_images: list[bytes] = []
        for page in book.pages:
            print(f"   стр. {page.page}/{len(book.pages)}: {', '.join(page.in_frame) or 'пусто'}…", flush=True)
            likeness, refs = select_references(book.cast, page.in_frame, sheets)
            img = generate_page_image(
                style_prompt=style_prompt,
                illustration_scene=page.illustration_scene,
                references=refs,
                child_age=args.age,
                camera=page.camera,
                likeness=likeness,
                palette=book.palette,
                light=page.light,
                prop_state=page.prop_state,
                props=page.props,
                setting=page.setting,
            )
            path = pages_dir / f"{page.page:02d}.jpg"
            path.write_bytes(img)
            page_images.append(img)

        print("8/8 PDF…", flush=True)
        pdf_bytes = build_pdf(book=book, page_images=page_images, cover_image=cover_bytes)
        pdf_path = out / "book.pdf"
        pdf_path.write_bytes(pdf_bytes)
        return pdf_path

    settings = get_settings()
    if not settings.openai_api_key:
        sys.exit("Нужен OPENAI_API_KEY в .env")

    page_count = args.pages if args.pages is not None else settings.mvp_pages
    if not 2 <= page_count <= settings.max_pages:
        sys.exit(f"Число страниц должно быть от 2 до {settings.max_pages}")
    found = get_class(args.theme)
    if not found or found[0].id != args.door:
        sys.exit(f"Класс «{args.theme}» не входит в дверь «{args.door}»")
    learning_goal = get_theme_learning_goal(args.theme) or args.theme
    style_prompt = get_style_illustration_brief(args.style) or ""

    run_id = uuid.uuid4()
    out = OUTPUT_DIR / str(run_id)
    out.mkdir(parents=True, exist_ok=True)
    pages_dir = out / "pages"
    pages_dir.mkdir(exist_ok=True)

    photo_bytes = args.photo.read_bytes()
    (out / "photo.jpg").write_bytes(photo_bytes)
    meta = {
        "child_name": args.name,
        "child_age": args.age,
        "door_id": args.door,
        "theme_id": args.theme,
        "who": args.who,
        "scene": args.scene,
        "style_id": args.style,
        "problem": args.problem,
        "register": args.register,
        "photo": str(args.photo),
        "page_count": page_count,
    }
    (out / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    try:
        with order_trace(
            str(run_id),
            theme_id=args.theme,
            style_id=args.style,
            child_name=args.name,
        ):
            pdf_path = _generate_book_local()
        print(f"\nГотово: {out}")
        print(f"PDF: {pdf_path}")
    except StoryQualityError as exc:
        _write_json(out / "story_review.json", exc.audit)
        sys.exit("История не прошла редакторскую проверку; диагноз сохранён в story_review.json")
    finally:
        flush_langfuse()


if __name__ == "__main__":
    main()
