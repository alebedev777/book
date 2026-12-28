# Приложение `app`

FastAPI API, доменная логика и точки входа для Celery. Импорты в коде: `from app.<модуль> import …` при `PYTHONPATH`, указывающем на каталог `backend`.

## Точки входа

| Модуль | Запуск |
|--------|--------|
| `main.py` | `uvicorn app.main:app` — HTTP API |
| `migrate.py` | `python -m app.migrate` — Alembic для старых баз |
| `worker/celery_app.py` | `celery -A app.worker.celery_app:celery_app worker` |
| `worker/celery_app.py` | `celery -A app.worker.celery_app:celery_app beat` |

Long polling бота — отдельный пакет [`bot/`](../../bot/README.md) в корне репозитория.

## Структура

```
app/
  main.py, config.py, db.py, errors.py, schemas.py   # каркас API
  auth.py, telegram_auth.py                            # initData Mini App
  models/              # SQLAlchemy
  routers/             # HTTP-маршруты Mini App
  worker/              # Celery: пайплайн, доставка, расписание, видео
  story/               # генерация текста истории
  orders/              # заказ: service, context, submit, present
  support/             # топики поддержки (threads, payload, store, topic)
  telegram/            # notify.py — Bot API из backend/worker
  billing.py, store.py   # тарифы, баланс, покупки
  catalog.py, child_context.py, theme_dialog.py
  image_generator.py, art_director.py, pdf_builder.py, …
  storage.py, uploads.py
  alembic → ../alembic/
```

## Пакеты по смыслу

| Пакет / группа | Содержимое |
|----------------|------------|
| **`routers/`** | `catalog`, `orders`, `characters`, `payments`, `extras`, `portraits`, `theme_dialog`, `account`, `child_context`, `assets` |
| **`worker/`** | `tasks`, `pipeline`, `pictures`, `delivery`, `schedule`, `video`, `maintenance`, `celery_app` |
| **`orders/`** | `service` — создание и лимиты; `context` — снимок анкеты; `submit` — `POST /api/orders`; `present` — список книг и повторная отправка PDF |
| **`support/`** | `threads` — relay и открытие топика; `thread_store`, `thread_payload`, `thread_topic` |
| **`telegram/`** | `notify` — sendMessage, документы, кнопки книги (используется API, worker и support) |
| **`story/`** | бриф, шаги, проверки, сборка JSON истории |
| **Корень `app/`** | всё остальное: LLM, изображения, PDF, видео, подсказки, биллинг, наблюдаемость |

Каталог тем и стилей — [`shared/`](../../shared/) (`SHARED_DIR`).

## Связь с ботом

- Тексты уведомлений и кнопок — [`bot/texts.py`](../../bot/texts.py).
- Бот читает `app.order_present` → **`app.orders.present`**, `app.support.threads`, `app.store`, `app.characters_service`.