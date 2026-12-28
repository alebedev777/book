# Менеджерский бот (long polling)

Операции в супергруппе: ответы клиентам из топиков, `/stats`, `/ad`. Не обслуживает ЛС родителей.

## Запуск

```bash
PYTHONPATH=backend:. uv run --project backend python -m manager_bot.main
```

Нужны `MANAGER_BOT_TOKEN`, `MANAGER_CHAT_ID` или `FEEDBACK_CHAT_ID`, `MANAGER_ADMIN_IDS`.

Клиентский бот (`bot.main`) по-прежнему нужен для ЛС, Mini App и доставки книг. Оба бота должны быть админами в супергруппе; топики форума создаёт клиентский бот через API.