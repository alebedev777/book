# Приложение `app`

FastAPI API, доменная логика и точки входа для Celery. Импорты: `from app.<пакет>.<модуль> import …` при `PYTHONPATH=backend` (и `bot/` в корне, если трогаете `app.telegram.notify`).

## Точки входа

| Модуль | Запуск |
|--------|--------|
| `main.py` | `uvicorn app.main:app` — HTTP API |
| `migrate.py` | `python -m app.migrate` — Alembic для старых баз |
| `worker/celery_app.py` | `celery -A app.worker.celery_app:celery_app worker` / `beat` |

Long polling — [`bot/`](../../bot/README.md).

## Структура

```
app/
  main.py, config.py, db.py, errors.py, schemas.py
  auth.py, telegram_auth.py
  catalog.py                    # двери, темы, стили (shared/)
  characters_service.py, child_context.py, portraits.py
  theme_dialog.py, suggestions.py, video_queue.py
  text.py, uploads.py, storage.py, observability.py
  idea_schedule.py, migrate.py, schema_upgrade.py

  commerce/     billing, store, account_service
  generation/   openai_client, llm_json, prompts, vision,
                image_transport, image_generator, art_director, art_shape,
                model_profile, pdf_builder, book_video, reading_light,
                moderation, insights
  orders/       service, context, submit, present
  support/      threads, thread_payload, thread_store, thread_topic
  telegram/     notify
  models/
  routers/
  worker/
  story/
```

## Пакеты

| Пакет | Назначение |
|--------|------------|
| **`commerce/`** | `billing` — резерв и возврат книг, рубли, реферальный код; `store` — баланс, офферы, подписки; `account_service` — рефералы и подсказки в топик |
| **`generation/`** | клиент OpenAI, промпты, JSON-chat, картинки, арт-дирекция, PDF, TTS/видео, модерация, инсайты для идей |
| **`orders/`** | жизненный цикл заказа до очереди worker |
| **`support/`** | форум-топики поддержки |
| **`telegram/`** | HTTP к Bot API |
| **`routers/`** | HTTP Mini App |
| **`worker/`** | Celery-пайплайн книги |
| **`story/`** | сборка текста истории (поверх `generation.llm_json` и `catalog`) |

Каталог контента — [`shared/`](../../shared/) (`SHARED_DIR`).

## Бот

- Копирайт: [`bot/texts.py`](../../bot/texts.py).
- Импорты: `app.commerce.store`, `app.commerce.billing`, `app.orders.present`, `app.support.threads`.