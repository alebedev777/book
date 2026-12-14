# Персонализированные детские книги (Telegram Mini App)

Монорепозиторий: FastAPI + Celery + MinIO + Postgres, Telegram-бот (Aiogram), React Mini App.

## Требования

- **Рекомендуется:** Docker Desktop (весь стек).
- Локальный venv: **Python 3.11+** (`backend/pyproject.toml`). На macOS со встроенным Python 3.9 используйте Docker или `brew install python@3.12`, затем `python3.12 -m venv backend/.venv`.

Если `pip install` падает с ошибкой `cacert.pem` — удалите сломанный venv (`rm -rf backend/.venv`) и создайте заново после появления сети и рабочего Python 3.11+.

## Быстрый старт

1. Скопируйте `.env.example` → `.env`, задайте `BOT_TOKEN`, при необходимости `OPENAI_API_KEY` и `OPENAI_BASE_URL` (если ходите через прокси).
2. Поднимите весь стек из **корня репозитория**:

```bash
docker compose up --build
```

Сервисы: `postgres`, `redis`, `minio`, `api`, `worker`, `beat`, `bot`. Статическая Mini App в nginx: `docker compose --profile miniapp up --build`.

Если порты заняты (например Langfuse на 5432), задайте в `.env`:

```bash
BOOK_POSTGRES_PORT=5433
BOOK_REDIS_PORT=6380
BOOK_MINIO_PORT=9002
BOOK_API_PORT=8000
BOOK_MINIAPP_PORT=5173
```

3. Backend локально (через [uv](https://docs.astral.sh/uv/)):

```bash
cd backend && uv sync && uv run uvicorn app.main:app --reload --port 8000
```

4. Mini App (локально с hot reload):

```bash
cd miniapp && npm install && npm run dev
```

С телефона `/ создание заказа` API должен быть доступен публично: в `miniapp/.env` задайте `VITE_API_URL` (см. ниже).

## Проверка в Telegram (локальный mini app)

Telegram открывает Web App **только по HTTPS** (кроме тестов в десктопном клиенте). Типовой сценарий:

1. Поднимите API и worker (`docker compose up` или uvicorn + celery локально).
2. Запустите mini app: `cd miniapp && npm run dev` (порт 5173).
3. Два туннеля (пример с [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/)):

```bash
cloudflared tunnel --url http://127.0.0.1:5173
cloudflared tunnel --url http://127.0.0.1:8000
```

4. В **корневом `.env`**:
   - `MINI_APP_URL=https://<url-туннеля-5173>/` (со слэшем на конце)
   - перезапустите `bot` (контейнер или `uv run python bot/main.py`)
5. В **`miniapp/.env`** (для Vite): `VITE_API_URL=https://<url-туннеля-8000>` и **перезапустите** `npm run dev` (URL вшивается при старте).
6. В [@BotFather](https://t.me/BotFather): `/mybots` → ваш бот → **Bot Settings → Menu Button** (или Web App) → URL = тот же `MINI_APP_URL`.
7. В Telegram: `/start` → «Создать книгу». `initData` пойдёт на API; заказ обработает worker.

Альтернатива туннелю для фронта: `docker compose --profile miniapp up --build` и туннель на порт `BOOK_MINIAPP_PORT` (nginx), но для разработки удобнее Vite.

## OpenAI через прокси

- `OPENAI_BASE_URL` — база API без `/images` (для RouterAI: `https://routerai.ru/api/v1`).
- Картинки: `POST {OPENAI_BASE_URL}/images` (как в [доке RouterAI](https://routerai.ru/docs/guides/overview/multimodal/image-generation)).
- `OPENAI_VISION_MODEL` — отдельная модель для разбора фото ребёнка (если chat-модель без vision).

## API

- `GET /health`
- `GET /api/doors`, `GET /api/styles`
- `POST /api/orders` (multipart: init_data, door_id, theme_id как класс, style_id, child_name, photo, consent; для взрослых классов ещё story_who и story_scene)
- `GET /api/orders/{id}?init_data=...`

Без `OPENAI_API_KEY` worker генерирует демо-книгу (заглушки текста и картинок) для проверки пайплайна.

## Локальная генерация в `output/` (без БД)

Проверка промптов и картинок одной командой — ключи из корневого `.env`:

```bash
cd backend && uv run python scripts/generate_book_local.py /path/to/photo.jpg
```

Другое имя или тема:

```bash
uv run python scripts/generate_book_local.py /path/to/photo.jpg --name Андрей --age 10 --door feeling --theme fear --style disney
```

Результат: `output/<uuid>/` — `book.pdf`, `cover.jpg`, `hero_reference.jpg`, `cast/*.jpg`, `pages/*.jpg`, `story.json`.

## Langfuse (локально)

1. Подними Langfuse (у вас уже может быть стек на `localhost:3000`).
2. В UI: **Project → Settings → API Keys** → скопируй `pk-lf-…` и `sk-lf-…` в `.env`:
   - `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`
   - `LANGFUSE_BASE_URL=http://127.0.0.1:3000` (или `LANGFUSE_HOST` — то же самое)
3. Перезапусти **worker** и **api** (трассы идут из Celery при генерации книги).
4. В Langfuse: трасса `generate_book` → вложенные `story_text`, `character_vision`, `cast`, `art_direction`, `hero_reference`, `cast_reference`, `cover_image`, `page_image`, вызовы chat через OpenAI SDK.
5. Генерация v6 использует промпты `book/v6/concepts`, `concept_review`, `situation`, `spine`, `prose`, `review`, `rewrite`, `cast`, `design`, `image_page`, `image_cover` (каждое имя с префиксом `book/v6/`, метка `production`). Чат выбора темы сохраняет имя `theme_chat`. Старые промпты без префикса не подменяют новый формат. Файлы в `shared/prompts/` — fallback и исходник для публикации:

```bash
cd backend && uv run python scripts/push_prompts.py
```

Пустые ключи — трассировка и Langfuse-промпты отключены, текст берётся из файлов.

## Генерация истории и проверка качества

Внешность героя определяется до текста. Автор предлагает три замысла, редактор выбирает подходящий или отклоняет все. Из выбранного замысла строятся причинный план и общий справочник мест и предметов. Темы ограничивают факты, но больше не диктуют четыре обязательных хода. Обычные темы не передают автору готовое воспитательное действие или обязательную реплику из каталога. Для трудных тем сохраняются факты, требования к их прямому называнию и критерии бережной истории.

Редактор возвращает два независимых блока. `child_editor` проверяет интерес, самостоятельность героя, причинность, финал, отсутствие назидательности, исходные факты и согласованность с рисунками. `meaning_editor` проверяет, выражен ли смысл через действия, эмоциональную бережность, ценность для взрослого, возрастную уместность и возможность разговора после чтения. Провал любого блока нельзя замаскировать общей положительной оценкой: замечания направляются на правку прозы, перепланирование или замену замысла. `STORY_MAX_ATTEMPTS` (по умолчанию 3, от 1 до 5) ограничивает цикл; внутри попытки возможна одна правка прозы. После исчерпания бюджета книга не передаётся художнику, заказ завершается с `story_quality_failed`, резерв возвращается без дополнительных Celery-повторов. Это ограничение редакторского цикла; обычные ошибки транспорта сохраняют существующие повторы Celery.

Ограничение длины зависит от возраста, минимального числа слов на страницу нет. Пауза необязательна. Worker и локальный скрипт используют `MVP_PAGES`; параметр `--pages` локального скрипта переопределяет его.

В `order.story_json.generation` сохраняются причинная цепочка с общим миром, постраничный план и редакторский аудит. Для отказа сохраняется аудит. Он включает варианты замысла, решения редактора, модель и использованные версии/хеши текстовых промптов. Художник получает тот же мир и план; в запрос картинки передаются описание места и предметы конкретной страницы. Это согласование входов, а не автоматическое доказательство качества нарисованных изображений.

Автоматические проверки без API, БД и отправки сообщений:

```bash
cd backend
uv run python -m unittest discover -s tests -v
```

Повторяемая оценка на четырёх фиксированных запросах (вызывает настроенную модель, без изображений и БД):

```bash
cd backend
uv run python scripts/evaluate_stories.py --compare-baseline
# Выбор отдельных запросов и файла конфигурации:
uv run python scripts/evaluate_stories.py --env-file ../.env --case fear --case grief --compare-baseline
```

Скрипт использует локальные промпты без Langfuse, сохраняет тексты, редакторский аудит, длительность и обезличенные пары `blind_A.json` / `blind_B.json` с отдельным ключом. Второй вариант — история одним вызовом той же модели. `human_rating.json` предназначен для слепого сравнения интереса, естественности, назидательности и желания перечитать. Автотесты проверяют работу конвейера; художественное преимущество устанавливается этим сравнением, а не числом прошедших тестов.

## Деплой на VPS

Пошагово: [docs/DEPLOY-VPS.md](docs/DEPLOY-VPS.md) (Docker, nginx, Let's Encrypt). **Нужен домен** на IP сервера — Telegram требует HTTPS.

## Структура

- `backend/` — API, worker, PDF, генерация
- `bot/` — long polling, кнопка WebApp
- `miniapp/` — мастер заказа
- `shared/` — темы, стили, промпты
