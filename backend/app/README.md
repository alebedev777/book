# Приложение `app`

FastAPI API, доменная логика и Celery. Импорты: `from app.<пакет>.<модуль> import …` при `PYTHONPATH=backend` (для тестов меню и копирайта бота — `PYTHONPATH=backend:.`).

## Точки входа

| Модуль | Запуск |
|--------|--------|
| `main.py` | `uvicorn app.main:app` |
| `migrate.py` | `python -m app.migrate` |
| `worker/celery_app.py` | `celery -A app.worker.celery_app:celery_app worker` / `beat` |

Long polling — [`bot/`](../../bot/README.md).

## Куда класть новый код

| Задача | Куда |
|--------|------|
| HTTP Mini App | `routers/` (тонко: валидация формы → доменный пакет) |
| Баланс, цены, покупки | `commerce/` |
| Создание/доставка заказа | `orders/` |
| Герой, анкета, портреты | `characters/` |
| Текст истории | `story/` |
| LLM / промпты / JSON-chat | `generation/llm/` |
| Запросы к image API, генерация кадров | `generation/images/` |
| Арт-дирекция по тексту книги | `generation/art/` |
| PDF, видео, озвучка | `generation/render/` |
| Тексты исходящих сообщений в Telegram (API/worker) | `messaging/` |
| Меню и карточки только в чате бота | [`bot/texts.py`](../../bot/texts.py) (может импортировать `messaging/`) |
| Диалог «своя тема» | `dialogs/` |
| Поддержка, форум-топики | `support/` |
| Bot API без polling | `telegram/notify.py` |
| Фоновые задачи | `worker/` |
| S3, фото заказа | `storage.py`, `uploads.py` |
| Темы и стили каталога | `catalog.py` + [`shared/`](../../shared/) |

**Правило слоёв:** `routers/` не зовёт `generation.*` напрямую, кроме тонких эндпоинтов (theme dialog, portraits) — логику держать в `characters/`, `dialogs/`, `orders/`.

## Словарь (чтобы не путать)

| Имя | Это |
|-----|-----|
| `app.storage` | S3/MinIO: файлы заказов и персонажей |
| `app.commerce.store` | Баланс пользователя, офферы, подписки (не S3) |
| `app.support.thread_store` | Строки `ClientThread` в Postgres |
| `bot/` | Long polling, reply-меню, карточки в чате |
| `app.telegram.notify` | `sendMessage` / документы из API и worker |
| `app.messaging` | Строки, которые шлёт backend/worker (кнопки книги, видео, идеи) |

## Структура

```
app/
  main.py, config.py, db.py, errors.py, schemas.py
  auth.py, telegram_auth.py, catalog.py
  suggestions.py, text.py, uploads.py, storage.py, observability.py
  idea_schedule.py, migrate.py, schema_upgrade.py

  messaging/    constants, format
  commerce/     billing, store, account_service
  characters/   service, context, portraits
  generation/   см. generation/README.md
    llm/        openai_client, llm_json, prompts, model_profile, moderation, insights
    images/     transport, generator, vision
    art/        director, shape
    render/     pdf_builder, book_video, reading_light
  orders/       service, context, submit, present
  dialogs/      theme
  support/      threads, thread_payload, thread_store, thread_topic
  telegram/     notify
  models/, routers/, worker/, story/
```

## Тесты

```bash
PYTHONPATH=backend:. uv run --project backend python -m unittest discover -s backend/tests -p 'test_*.py'
```

См. [`tests/README.md`](../tests/README.md).

## Бот

- Меню и карточки с `User`: [`bot/texts.py`](../../bot/texts.py).
- Домен без polling: `app.commerce.*`, `app.orders.present`, `app.support.threads`, `app.messaging.*`.