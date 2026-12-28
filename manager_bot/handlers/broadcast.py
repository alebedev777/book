from __future__ import annotations

import logging
from asyncio import to_thread

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import BaseFilter, Command
from aiogram.types import CallbackQuery, Message

from app.broadcast.access import broadcast_allowed
from app.broadcast.audience import list_recipient_ids
from app.broadcast.draft import (
    acquire_active_lock,
    clear_draft,
    load_draft,
    save_draft,
)
from app.broadcast.payload import draft_from_api_message
from app.reporting.manager_chat import digest_thread_id, manager_admin_ids
from app.worker.tasks import run_client_broadcast
from manager_bot.keyboards import broadcast_preview_keyboard
from bot.payload import api_message
from manager_bot.texts import (
    BROADCAST_BUSY,
    BROADCAST_CANCELLED,
    BROADCAST_EDIT_MEDIA_PROMPT,
    BROADCAST_EDIT_TEXT_PROMPT,
    BROADCAST_EMPTY,
    BROADCAST_MEDIA_REMOVED,
    BROADCAST_PREVIEW_HEADER,
    BROADCAST_PROMPT,
    BROADCAST_SENDING,
    PARSE_MODE,
)

logger = logging.getLogger(__name__)

INPUT_STEPS = frozenset({"await_content", "await_text_edit", "await_media"})


def _context(message: Message) -> tuple[int | None, int | None, int | None]:
    user_id = message.from_user.id if message.from_user else None
    return user_id, message.chat.id, message.message_thread_id


def _callback_context(callback: CallbackQuery) -> tuple[int | None, int | None, int | None]:
    user_id = callback.from_user.id if callback.from_user else None
    message = callback.message
    if message is None:
        return user_id, None, None
    return user_id, message.chat.id, message.message_thread_id


async def delete_quiet(bot: Bot, chat_id: int, message_id: int | None) -> None:
    if not message_id:
        return
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except TelegramAPIError:
        logger.info("Could not delete message %s in %s", message_id, chat_id)


async def _delete_prompts(bot: Bot, draft: dict, chat_id: int) -> None:
    for mid in draft.get("prompt_message_ids") or []:
        await delete_quiet(bot, chat_id, int(mid))


def _content_from_draft(draft: dict) -> dict:
    return {
        "text": draft.get("text") or "",
        "caption": draft.get("caption") or "",
        "entities": draft.get("entities"),
        "caption_entities": draft.get("caption_entities"),
        "media": draft.get("media"),
    }


async def _send_preview(bot: Bot, chat_id: int, draft: dict, *, thread_id: int | None) -> int:
    markup = broadcast_preview_keyboard(has_media=bool(draft.get("media")))
    media = draft.get("media")
    text = (draft.get("text") or "").strip()
    caption = (draft.get("caption") or text or "").strip()
    entities = draft.get("entities")
    caption_entities = draft.get("caption_entities")
    common = {"chat_id": chat_id, "reply_markup": markup}
    if thread_id is not None:
        common["message_thread_id"] = thread_id

    if media:
        kind = media["kind"]
        file_id = media["file_id"]
        cap = f"{BROADCAST_PREVIEW_HEADER}\n\n{caption}" if caption else BROADCAST_PREVIEW_HEADER
        cap_entities = caption_entities
        if caption and caption_entities:
            header_len = len(f"{BROADCAST_PREVIEW_HEADER}\n\n")
            cap_entities = [
                {**entity, "offset": int(entity["offset"]) + header_len}
                for entity in caption_entities
                if isinstance(entity, dict)
            ]
        extra = {**common, "caption": cap[:1024]}
        if cap_entities:
            extra["caption_entities"] = cap_entities
        if kind == "photo":
            sent = await bot.send_photo(photo=file_id, **extra)
        elif kind == "video":
            sent = await bot.send_video(video=file_id, **extra)
        elif kind == "document":
            sent = await bot.send_document(document=file_id, **extra)
        elif kind == "audio":
            sent = await bot.send_audio(audio=file_id, **extra)
        else:
            sent = await bot.send_voice(voice=file_id, **common)
        return sent.message_id

    body = f"{BROADCAST_PREVIEW_HEADER}\n\n{text}"
    extra = {**common, "text": body}
    if entities:
        header_len = len(f"{BROADCAST_PREVIEW_HEADER}\n\n")
        extra["entities"] = [
            {**entity, "offset": int(entity["offset"]) + header_len}
            for entity in entities
            if isinstance(entity, dict)
        ]
    sent = await bot.send_message(**extra)
    return sent.message_id


async def _refresh_preview(
    bot: Bot,
    draft: dict,
    manager_user_id: int,
    chat_id: int,
    *,
    thread_id: int | None,
) -> None:
    await delete_quiet(bot, chat_id, draft.get("preview_message_id"))
    preview_id = await _send_preview(bot, chat_id, draft, thread_id=thread_id)
    draft["preview_message_id"] = preview_id
    draft["step"] = "preview"
    save_draft(manager_user_id, draft)


async def on_ad(message: Message) -> None:
    user_id, chat_id, thread_id = _context(message)
    if not broadcast_allowed(user_id, chat_id, thread_id):
        admins = manager_admin_ids()
        if not admins:
            await message.answer(
                "Команда /ad не настроена: задайте MANAGER_ADMIN_IDS в .env."
            )
        elif user_id is not None and (not admins or user_id not in admins):
            await message.answer(
                f"Нет доступа к /ad. Добавьте id {user_id} в MANAGER_ADMIN_IDS."
            )
        elif not in_digest_thread(message):
            digest = digest_thread_id()
            hint = "General (топик 1)" if digest == 1 else f"тред {digest}"
            await message.answer(f"Команда /ad только в треде сводки: {hint}.")
        return
    assert user_id is not None and chat_id is not None
    clear_draft(user_id)
    draft = {
        "step": "await_content",
        "prompt_message_ids": [],
        "preview_message_id": None,
        "text": "",
        "caption": "",
        "entities": None,
        "caption_entities": None,
        "media": None,
    }
    await delete_quiet(message.bot, chat_id, message.message_id)
    prompt = await message.answer(BROADCAST_PROMPT, parse_mode=PARSE_MODE)
    draft["prompt_message_ids"].append(prompt.message_id)
    save_draft(user_id, draft)


async def on_broadcast_message(message: Message) -> None:
    user_id, chat_id, thread_id = _context(message)
    if not broadcast_allowed(user_id, chat_id, thread_id) or user_id is None or chat_id is None:
        return
    draft = await to_thread(load_draft, user_id)
    if not draft or draft.get("step") not in INPUT_STEPS:
        return

    parsed = draft_from_api_message(api_message(message))
    step = draft["step"]
    await delete_quiet(message.bot, chat_id, message.message_id)

    if step == "await_text_edit":
        if not parsed or not ((parsed.get("text") or "").strip()):
            warn = await message.answer(BROADCAST_EMPTY, parse_mode=PARSE_MODE)
            draft.setdefault("prompt_message_ids", []).append(warn.message_id)
            save_draft(user_id, draft)
            return
        if parsed.get("media"):
            warn = await message.answer(BROADCAST_EDIT_TEXT_PROMPT, parse_mode=PARSE_MODE)
            draft.setdefault("prompt_message_ids", []).append(warn.message_id)
            save_draft(user_id, draft)
            return
        draft["text"] = parsed["text"]
        draft["caption"] = parsed.get("caption") or parsed["text"]
        draft["entities"] = parsed.get("entities")
        draft["caption_entities"] = parsed.get("caption_entities")
        await _delete_prompts(message.bot, draft, chat_id)
        draft["prompt_message_ids"] = []
        await _refresh_preview(message.bot, draft, user_id, chat_id, thread_id=thread_id)
        return

    if step == "await_media":
        if not parsed or not parsed.get("media"):
            warn = await message.answer(BROADCAST_EDIT_MEDIA_PROMPT, parse_mode=PARSE_MODE)
            draft.setdefault("prompt_message_ids", []).append(warn.message_id)
            save_draft(user_id, draft)
            return
        draft["media"] = parsed["media"]
        if parsed.get("caption"):
            draft["caption"] = parsed["caption"]
            draft["caption_entities"] = parsed.get("caption_entities")
            draft["text"] = parsed.get("text") or parsed["caption"]
        await _delete_prompts(message.bot, draft, chat_id)
        draft["prompt_message_ids"] = []
        await _refresh_preview(message.bot, draft, user_id, chat_id, thread_id=thread_id)
        return

    # await_content
    if not parsed:
        warn = await message.answer(BROADCAST_EMPTY, parse_mode=PARSE_MODE)
        draft.setdefault("prompt_message_ids", []).append(warn.message_id)
        save_draft(user_id, draft)
        return
    draft["text"] = parsed.get("text") or parsed.get("caption") or ""
    draft["caption"] = parsed.get("caption") or draft["text"]
    draft["entities"] = parsed.get("entities")
    draft["caption_entities"] = parsed.get("caption_entities")
    draft["media"] = parsed.get("media")
    await _delete_prompts(message.bot, draft, chat_id)
    draft["prompt_message_ids"] = []
    await _refresh_preview(message.bot, draft, user_id, chat_id, thread_id=thread_id)


async def on_broadcast_callback(callback: CallbackQuery) -> None:
    user_id, chat_id, thread_id = _callback_context(callback)
    if not broadcast_allowed(user_id, chat_id, thread_id) or user_id is None or chat_id is None:
        await callback.answer()
        return
    data = callback.data or ""
    if not data.startswith("broadcast:"):
        await callback.answer()
        return

    draft = await to_thread(load_draft, user_id)
    if not draft:
        await callback.answer("Сессия истекла. Начните с /ad", show_alert=True)
        return
    bot = callback.bot
    message = callback.message
    assert bot is not None and message is not None

    if data == "broadcast:cancel":
        await delete_quiet(bot, chat_id, draft.get("preview_message_id"))
        await _delete_prompts(bot, draft, chat_id)
        clear_draft(user_id)
        await message.answer(BROADCAST_CANCELLED, parse_mode=PARSE_MODE)
        await callback.answer()
        return

    if data == "broadcast:edit_text":
        draft["step"] = "await_text_edit"
        await _delete_prompts(bot, draft, chat_id)
        prompt = await message.answer(BROADCAST_EDIT_TEXT_PROMPT, parse_mode=PARSE_MODE)
        draft["prompt_message_ids"] = [prompt.message_id]
        save_draft(user_id, draft)
        await callback.answer()
        return

    if data == "broadcast:edit_media":
        draft["step"] = "await_media"
        await _delete_prompts(bot, draft, chat_id)
        prompt = await message.answer(BROADCAST_EDIT_MEDIA_PROMPT, parse_mode=PARSE_MODE)
        draft["prompt_message_ids"] = [prompt.message_id]
        save_draft(user_id, draft)
        await callback.answer()
        return

    if data == "broadcast:remove_media":
        draft["media"] = None
        if not (draft.get("text") or "").strip():
            draft["step"] = "await_content"
            await delete_quiet(bot, chat_id, draft.get("preview_message_id"))
            draft["preview_message_id"] = None
            prompt = await message.answer(BROADCAST_MEDIA_REMOVED + "\n\n" + BROADCAST_PROMPT, parse_mode=PARSE_MODE)
            draft["prompt_message_ids"] = [prompt.message_id]
            save_draft(user_id, draft)
            await callback.answer()
            return
        await _refresh_preview(bot, draft, user_id, chat_id, thread_id=thread_id)
        await callback.answer()
        return

    if data == "broadcast:send":
        if draft.get("step") != "preview":
            await callback.answer(BROADCAST_EMPTY, show_alert=True)
            return
        if not await to_thread(acquire_active_lock, user_id):
            await callback.answer(BROADCAST_BUSY, show_alert=True)
            return
        content = _content_from_draft(draft)
        if not content.get("media") and not (content.get("text") or "").strip():
            await callback.answer(BROADCAST_EMPTY, show_alert=True)
            return
        total = len(await to_thread(list_recipient_ids))
        await delete_quiet(bot, chat_id, draft.get("preview_message_id"))
        draft["preview_message_id"] = None
        progress = await message.answer(
            f"{BROADCAST_SENDING}\n0 / {total}",
            parse_mode=PARSE_MODE,
        )
        draft["step"] = "sending"
        save_draft(user_id, draft)
        job = {
            "manager_user_id": user_id,
            "manager_chat_id": chat_id,
            "manager_thread_id": thread_id,
            "progress_message_id": progress.message_id,
            "content": content,
        }
        def _enqueue() -> None:
            run_client_broadcast.delay(job)

        await to_thread(_enqueue)
        await callback.answer("Рассылка запущена")
        return

    await callback.answer()


class HasBroadcastDraft:
    async def __call__(self, message: Message) -> bool:
        user_id, chat_id, thread_id = _context(message)
        if not broadcast_allowed(user_id, chat_id, thread_id) or user_id is None:
            return False
        if message.text and message.text.startswith("/"):
            return False
        draft = await to_thread(load_draft, user_id)
        return bool(draft and draft.get("step") in INPUT_STEPS)


def manager_chat_ids() -> set[int]:
    from app.config import get_settings

    settings = get_settings()
    return {cid for cid in (settings.manager_chat_id, settings.feedback_chat_id) if cid}


def in_digest_thread(message: Message) -> bool:
    digest = digest_thread_id()
    if digest is None:
        return message.message_thread_id is None
    return message.message_thread_id == digest


class DigestThreadFilter(BaseFilter):
    async def __call__(self, message: Message) -> bool:
        return in_digest_thread(message)