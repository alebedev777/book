# Клиентский Telegram-бот (long polling)

Только ЛС родителей: меню, Mini App, книги, идеи, пересылка в топик поддержки. Менеджерские `/stats` и `/ad` — в [`manager_bot/`](../manager_bot/README.md).

## Запуск

Из корня репозитория:

```bash
PYTHONPATH=backend:. uv run --project backend python -m bot.main
```

Нужен `BOT_TOKEN` в окружении (см. `app.config`).

## Структура

| Файл / папка | Назначение |
|--------------|------------|
| `main.py` | Точка входа, регистрация хендлеров в Dispatcher |
| `handlers/` | Реакции на команды, reply-клавиатуру и callback-и |
| `menu.py` | «Липкая» карточка меню внизу чата, баланс и список книг |
| `keyboards.py` | Reply- и inline-клавиатуры, Web App URL |
| `texts.py` | Все пользовательские тексты и HTML-карточки |
| `payload.py` | Сериализация сообщений для API поддержки, deep link `ref_*` |
| `runtime.py` | Имя бота для реферальных ссылок (заполняется при старте) |

Backend и воркеры импортируют копирайт из `bot.texts` (уведомления, PDF, идеи).