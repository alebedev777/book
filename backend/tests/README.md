# Тесты backend

Запуск из корня репозитория (нужен пакет `bot/` для `app.telegram.notify`):

```bash
PYTHONPATH=backend:. uv run --project backend python -m unittest discover -s backend/tests -p 'test_*.py'
```

Из каталога `backend` с тем же путём:

```bash
PYTHONPATH=.:.. uv run python -m unittest discover -s tests -p 'test_*.py'
```

С изолированной БД (см. семейный пилот в [README](../README.md)):

```bash
PILOT_TEST_DB=isolated PYTHONPATH=backend:. python -m unittest discover -s backend/tests
```

## Группы файлов

| Префикс | О чём |
|---------|--------|
| `test_client_threads` | топики поддержки и имена thread |
| `test_telegram_auth`, `test_bot_*` | бот и меню (импорты из `bot/`) |
| `test_story_*`, `test_theme_*` | текст истории и диалог темы |
| `test_book_*`, `test_child_context`, `test_family` | заказы, пилот, доставка, видео |
| `test_gift_books`, `test_model_routing` | биллинг и модели |
| `test_observability` | Langfuse |
| `test_suggestions` | идеи в боте |

Фикстуры сценариев истории — `story_fixtures.py`.