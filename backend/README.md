# Backend

Backend персонализированных детских книг для Telegram Mini App. Сервис предоставляет
FastAPI API, принимает заказы, ставит генерацию книги в Celery и хранит фотографии,
иллюстрации и PDF в S3-совместимом хранилище.

## Что входит в backend

Подробная карта модулей — [`app/README.md`](app/README.md).

- `app/main.py` — FastAPI и подключение `routers/`.
- `app/routers/` — HTTP Mini App: каталог, персонажи, заказы, оплата, поддержка, портреты.
- `app/messaging/` — тексты исходящих сообщений в Telegram из API/worker.
- `app/commerce/` — биллинг, баланс, покупки, рефералы.
- `app/characters/` — герои, анкета, портреты.
- `app/generation/` — LLM (`llm/`), картинки (`images/`), арт (`art/`), PDF/видео (`render/`); см. [`app/generation/README.md`](app/generation/README.md).
- `app/orders/` — заказ, снимок контекста, доставка в Telegram.
- `app/support/` — топики поддержки.
- `app/telegram/` — Bot API (`notify.py`).
- `app/worker/` — Celery-пайплайн и расписание.
- `app/models/` и `alembic/` — PostgreSQL.
- `app/story/` — текст истории; `app/catalog.py` — темы и стили из `shared/`.
- `scripts/` — локальная книга, тестовый заказ, Langfuse.
- `../shared/` — двери, темы, стили (`SHARED_DIR`).
- `../bot/` — клиентский long polling (ЛС).
- `../manager_bot/` — менеджерский long polling (`/stats`, `/ad`, ответы в топиках).

Основные внешние зависимости: PostgreSQL, Redis, S3/MinIO, Telegram Bot API и OpenAI-совместимый API.

## Быстрый старт через Docker Compose

Полный стек запускается из корня репозитория:

```bash
cd ..
cp .env.example .env
docker compose up --build
```

Compose поднимает `postgres`, `redis`, `minio`, `migrate`, `api`, `worker`, `beat` и `bot`.
Сервис `migrate` применяет Alembic до старта API, worker и бота.
Для запуска собранной Mini App добавьте профиль:

```bash
docker compose --profile miniapp up --build
```

Проверка API:

```bash
curl http://localhost:8000/health
```

Подробное описание запуска всей Mini App и локального HTTPS-туннеля находится в
[корневом README](../README.md).

## Локальный запуск backend

Требуется Python 3.11+ и [uv](https://docs.astral.sh/uv/). Сначала поднимите PostgreSQL,
Redis и MinIO, например через Compose, а затем выполните из этой папки:

```bash
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

В отдельных терминалах запустите worker и планировщик Celery:

```bash
uv run celery -A app.worker.celery_app:celery_app worker --loglevel=info
uv run celery -A app.worker.celery_app:celery_app beat --loglevel=info
```

API, worker и бот схему при старте не создают и не патчат. Обновление базы — только
`alembic upgrade head` или `python -m app.migrate`. Вторая команда нужна для старых баз
без таблицы `alembic_version`: она штампует ревизию `011` и затем накатывает head.

## Конфигурация

Настройки читаются из `.env` в корне репозитория, а не из `backend/.env`.
Скопируйте [`.env.example`](../.env.example) и измените значения по окружению.

Минимальный набор для локального запуска:

```dotenv
BOT_TOKEN=
DATABASE_URL=postgresql+asyncpg://book:book@localhost:5432/book
DATABASE_URL_SYNC=postgresql://book:book@localhost:5432/book
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1
S3_ENDPOINT=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
S3_BUCKET=book-assets
S3_PUBLIC_URL=http://localhost:9000/book-assets
```

Ключевые группы переменных:

| Группа | Переменные | Назначение |
| --- | --- | --- |
| Telegram | `BOT_TOKEN`, `MANAGER_BOT_TOKEN`, `MINI_APP_URL`, `API_PUBLIC_URL`, `BOT_USERNAME`, `SUPPORT_USERNAME` | Клиентский бот (ЛС, initData); менеджерский — сводки и ops в группе |
| Генерация | `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_CHAT_MODEL`, `OPENAI_VISION_MODEL`, `OPENAI_IMAGE_MODEL` | Текст, анализ фото и изображения |
| Данные | `DATABASE_URL`, `DATABASE_URL_SYNC` | Асинхронное API и синхронные Celery-задачи |
| Очередь | `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis и Celery |
| Файлы | `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET`, `S3_PUBLIC_URL` | Фото, иллюстрации, превью и PDF |
| Покупки | `PAYMENTS_ENABLED`, `PAYMENTS_STUB`, `*_PRICE_RUB`, `SECOND_HERO_DISCOUNT_PERCENT` | Каталог и тестовое подтверждение в одно нажатие |
| Поддержка | `FEEDBACK_CHAT_ID` | Супергруппа Telegram с форумными темами; `0` отключает создание тредов |
| Генерация | `MVP_PAGES`, `PHOTO_TTL_DAYS`, `RATE_LIMIT_ACTIVE_ORDERS` | Размер книги, TTL фотографий и ограничение активных заказов |
| Наблюдаемость | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | Трейсы и промпты Langfuse; ключи можно оставить пустыми |
| Менеджерская аналитика | `MANAGER_*`, `FEEDBACK_CHAT_ID` | Ежедневная сводка и алерты в супергруппу; см. [docs/stats-reporting.md](../docs/stats-reporting.md) |

`OPENAI_API_KEY` можно не задавать для проверки полного пайплайна: worker использует
демо-текст и тестовые изображения. Для реальной генерации он обязателен.
`BOT_TOKEN` обязателен для проверки настоящего Telegram `initData`.

## API

Документация OpenAPI доступна после запуска по адресам `/docs` и `/redoc`.

Публичные маршруты:

| Метод | Путь | Назначение |
| --- | --- | --- |
| `GET` | `/health` | Проверка доступности API |
| `GET` | `/api/doors` | Двери и доступные ситуации |
| `GET` | `/api/themes` | Темы каталога |
| `GET` | `/api/styles` | Стили иллюстраций |
| `GET` | `/api/assets/{key}` | Раздача разрешённых объектов `orders/` и `characters/` |

Маршруты Mini App требуют валидный Telegram Web App `init_data`:

| Метод | Путь | Назначение |
| --- | --- | --- |
| `GET` | `/api/me` | Профиль, персонажи, баланс и настройки аккаунта |
| `POST` / `PATCH` / `DELETE` | `/api/characters`, `/api/characters/{id}` | Создание, изменение и удаление персонажа |
| `POST` | `/api/orders` | Создание заказа; принимает `multipart/form-data` и ставит Celery-задачу |
| `GET` | `/api/orders/{id}` | Прогресс и результат заказа |
| `GET` | `/api/books` | Готовые книги пользователя |
| `POST` | `/api/orders/{id}/send` | Повторная отправка книги в Telegram |
| `GET` | `/api/referrals` | Реферальная статистика |
| `POST` | `/api/feedback` | Текстовое или голосовое предложение |
| `POST` | `/api/support` | Открытие клиентского топика поддержки |
| `POST` | `/api/theme-dialog` | Диалог для формулировки темы истории |
| `POST` | `/api/offers`, `/api/offers/{id}/buy` | Получить предложение и купить его одной кнопкой |
| `POST` | `/api/subscriptions/{id}`, `/api/subscriptions/retry/{order_id}` | Запуск, изменение расписания и повтор выпуска |
| `POST` | `/api/characters/{id}/portraits` | Получение, создание, правка и выбор вариантов |
| `POST` | `/api/videos` | Подтвердить выбор книг для озвучки |
| `POST` | `/api/orders/{id}/print`, `/api/orders/{id}/print-pdf` | Заявка менеджеру и PDF для домашней печати |

Для `GET` значение `init_data` передаётся query-параметром. Для `POST` и `PATCH` —
полем формы. API проверяет подпись Telegram и принадлежность персонажей и заказов
пользователю.

## Жизненный цикл заказа

1. `POST /api/orders` сохраняет входные файлы в MinIO и создаёт заказ.
2. `generate_book_task` запускает генерацию текста, героя, иллюстраций и PDF.
3. Прогресс проходит состояния `generating_text` → `generating_images` → `building_pdf` → `done`.
4. Готовый PDF и превью сохраняются в S3, после чего `send_book_task` доставляет книгу в Telegram.
5. Ошибка переводит заказ в `failed`; после исчерпания повторов резерв книги возвращается пользователю.

Планировщик Celery дополнительно запускает очистку старых фотографий, повторную доставку
недоставленных книг и ежедневные предложения тем.

## Видео с озвучкой

В корневом `.env` задайте `BOOK_VIDEO_ENABLED=true`. Если `OPENAI_BASE_URL=https://routerai.ru/api/v1`,
подойдёт уже заданный `OPENAI_API_KEY`. Для другого основного провайдера отдельно задайте
`ROUTERAI_API_KEY`. Голос по умолчанию — `longanhuan_v3.1`.

Подсветка фраз рассчитывается локально по длительности речи, паузам и пунктуации.
Синхронизация приблизительная. Дополнительных запросов к RouterAI для анимации нет.
При смене голоса страницы озвучиваются заново по первому запросу видео.

Из корня проекта пересоберите сервисы тестового стенда. В образ входит FFmpeg с libx264.

```bash
docker compose up -d --build api worker bot
```

1. В боте откройте «Мои книги» и выберите готовую книгу. Должно прийти одно сообщение с PDF, описанием и кнопками. В миниатюре передаём обложку или доступную иллюстрацию. Telegram может сам построить миниатюру PDF.
2. Нажмите «Видео с озвучкой». В библиотеке проверьте выбранную книгу, при необходимости купите пакет и нажмите «Озвучить выбранные». Бот пришлёт тихое сообщение об ожидании. Когда воркер начнёт работу, в чате появится индикатор отправки видео. Повторное нажатие во время подготовки не должно запустить вторую задачу.
3. Дождитесь MP4. Сообщение об ожидании должно исчезнуть. Проверьте произношение имени, совпадение текста с иллюстрациями, смену кадра в паузе и окончание последней фразы.
4. Нажмите кнопку ещё раз. Готовый MP4 для этой книги и голоса берётся из MinIO. После сбоя можно повторить запрос, ранее озвученные страницы сохраняются.

Для короткой проверки подойдёт подарочная книга из четырёх страниц. При первой озвучке каждая страница запускает один платный запрос к RouterAI с текстом страницы. Иллюстрации берутся из хранилища. Баланс книг у клиента не списывается.

Для проверки без Telegram и расходов на синтез в каталоге `backend` с установленным FFmpeg выполните
`PYTHONPATH=.. uv run python -m unittest discover -s tests -p 'test_book_*.py'`.
Тест сборки использует две демонстрационные страницы и аудиодорожку с тишиной.

## Миграции и проверка

```bash
uv run alembic upgrade head
uv run python -m unittest discover -s tests -p 'test_*.py'
```

Тесты в `tests/` покрывают прежде всего маршрутизацию Telegram-форумных топиков.
Проверка внешних сервисов, Telegram-доставки и реальной генерации требует запущенного
стека и не заменяется unit-тестами.

## Локальные скрипты

Генерация книги без БД, Celery и MinIO; нужен `OPENAI_API_KEY`:

```bash
uv run python scripts/generate_book_local.py /path/to/photo.jpg
uv run python scripts/generate_book_local.py /path/to/photo.jpg \
  --name Андрей --age 10 --door feeling --theme fear --style anime
```

Результат записывается в `../output/<uuid>/`.

Тестовый заказ через базу и worker:

```bash
uv run python scripts/run_sample_order.py /path/to/photo.jpg [имя] [theme_id] [style_id] [door_id]
```

Публикация fallback-промптов в Langfuse:

```bash
uv run python scripts/push_prompts.py
```

Не добавляйте `.env`, фотографии, ключи API и сгенерированные файлы в git.


## Семейный пилот

Настройки берутся из корневого [образца окружения](../.env.example). После изменения пересоздайте API, бот, worker и beat, соберите Mini App. Схему расширяют миграции Alembic `011` и `012`; перед стартом приложения выполните `alembic upgrade head` или `python -m app.migrate`. Для пилота используйте отдельное тестовое окружение. Отключение покупок сохраняет выданные права и запланированные генерации.

- `PAYMENTS_ENABLED=true` и `PAYMENTS_STUB=true` вместе открывают тестовые покупки. Кнопка подтверждает серверное предложение со сроком 15 минут. Повторный запрос с тем же номером безопасен. Отключение любого флага закрывает новые покупки. Операции с меткой `pilot` не меняют выручку и реферальные начисления.
- `FREE_BOOK_INTERVAL=P1M` даёт мини-книгу через календарный месяц после успешной выдачи. Для теста можно поставить `P1D`. Интервал считается по `SUGGESTION_TIMEZONE`. Повторный запрос заказа передаёт тот же `request_id`. Для новой книги нужен новый UUID.
- `SUBSCRIPTION_MONTH_PRICE_RUB`, `SINGLE_BOOK_PRICE_RUB`, `VIDEO_PACK_1_PRICE_RUB`, `VIDEO_PACK_5_PRICE_RUB`, `VIDEO_PACK_10_PRICE_RUB` задают полные цены в рублях. Дробная часть отделяется точкой. Пустая цена скрывает продукт. `SECOND_HERO_DISCOUNT_PERCENT` применяется ко второму герою. При подключении позже стоимость пропорциональна оставшимся выпускам.
- `BOOK_PACK_3_PRICE_RUB`, `BOOK_PACK_5_PRICE_RUB`, `BOOK_PACK_10_PRICE_RUB` задают цену целого пакета для одного героя. Если поле пустое, сервер умножает `SINGLE_BOOK_PRICE_RUB` на количество книг. Остатки пакета не зависят от бесплатной книги и подписки.
- `MINI_TEXT_MODEL`, `MINI_FAST_MODEL`, `MINI_VISION_MODEL`, `MINI_IMAGE_MODEL` задают текст, служебные запросы, анализ фотографии и рисунки мини-книги. Для большой книги используются соответствующие `FULL_*`, а также `FULL_PORTRAIT_MODEL` и `FULL_PANORAMA_MODEL`. В шаблоне указаны идентификаторы RouterAI. Для другого провайдера подберите совместимые модели с поддержкой референсов. Новые заказы фиксируют профиль при создании. `OPENAI_*` остаются для старых заказов и вызовов вне генерации.
- Месяц — 30 ежедневных выпусков. После покупки завершите настройку каждого героя. На карточке доступны имя и фото, анкета и близкие. По подписке можно сравнить три портрета, указать две правки на человека, переключиться на близкого и утвердить другой вариант. При замене фото старые варианты этого человека удаляются. Разовый заказ использует утверждённые образы в том же стиле, при их отсутствии создаёт автоматические.
- Beat каждую минуту проверяет сроки. `SUBSCRIPTION_LEAD_MINUTES` задаёт запас на подготовку. Отправка начинается по местному времени семьи. При задержке сборки книга приходит позже. После простоя более четырёх часов пропущенные выпуски собираются для библиотеки. В случае ошибки родитель может повторить конкретный выпуск. Для следующего месяца покупку повторяют вручную.
- `BOOK_VIDEO_ENABLED=true` и ключ озвучки открывают пакеты. Для печати через менеджера нужен `FEEDBACK_CHAT_ID` с настроенными темами. PDF для домашней печати можно получить самостоятельно. У старых книг доступен исходный PDF. Проверьте сгиб на бумаге до тиража.

Для проверки с PostgreSQL укажите обе переменные подключения к одноразовой БД и `PILOT_TEST_DB=isolated`. Из корня запустите `PYTHONPATH=backend:. python -m unittest discover -s backend/tests` в окружении backend. Тесты создают синтетические записи. Сервисы хранения, модели и Telegram подменяются. Для проверки PDF по страницам установите pypdf в тестовую среду, для теста видеокодирования нужен ffmpeg.
