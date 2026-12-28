# Тесты backend

Запуск из корня репозитория:

```bash
PYTHONPATH=backend:. uv run --project backend python -m unittest discover -s backend/tests -p 'test_*.py'
```

Из каталога `backend`:

```bash
PYTHONPATH=.:.. uv run python -m unittest discover -s tests -p 'test_*.py'
```

С изолированной БД (см. семейный пилот в [README](../README.md)):

```bash
PILOT_TEST_DB=isolated PYTHONPATH=backend:. python -m unittest discover -s backend/tests
```

## Раскладка по папкам

| Каталог | Файлы |
|---------|--------|
| `bot/` | `test_bot_menu*.py` |
| `commerce/` | `test_gift_books.py` |
| `characters/` | `test_child_context.py`, `test_family.py` |
| `orders/` | `test_book_delivery.py`, `test_story_catalog.py` |
| `generation/` | `test_book_integration.py`, `test_book_video.py`, `test_model_routing.py` |
| `story/` | `test_story_*.py`, `story_fixtures.py` |
| `support/` | `test_client_threads.py` |
| `dialogs/` | `test_theme_dialog.py` |
| *(корень `tests/`)* | `test_suggestions.py`, `test_theme_guidance.py`, `test_telegram_auth.py`, `test_observability.py` |

Импорты в тестах — абсолютные (`from app…`, `from bot…`), перенос файла не меняет patch-пути к коду приложения.