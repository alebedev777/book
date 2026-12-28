# Stats & Reporting

Операционная аналитика для менеджерской супергруппы Telegram (форум). Источник данных — Postgres; себестоимость генерации — Langfuse (опционально).

## Канал доставки

| Переменная | Назначение |
| --- | --- |
| `MANAGER_CHAT_ID` | ID супергруппы; если `0`, используется `FEEDBACK_CHAT_ID` |
| `MANAGER_DIGEST_THREAD_ID` | Тред ежедневной сводки; `0` — General (`message_thread_id=1`) |
| `MANAGER_OPS_QUEUE_THREAD_ID` | Алерты очереди и «застрявших» заказов |
| `MANAGER_OPS_PRINT_THREAD_ID` | Дубль карточек новых заявок на печать |
| `MANAGER_BOT_TOKEN` | Токен менеджерского бота: сводки beat, `/stats`, `/ad`, ответы в топиках |
| `MANAGER_ADMIN_IDS` | Telegram user id менеджеров через запятую (команды `/stats`, `/ad` у менеджер-бота) |
| `BROADCAST_RATE_PER_SEC` | Скорость маркетинговой рассылки `/ad` в ЛС клиентам (по умолчанию 20) |
| `BOT_TOKEN` | Клиентский бот: ЛС, initData Mini App, доставка книг и тело рассылки в ЛС |
| `MANAGER_DIGEST_HOUR` | Час ежедневной сводки в `SUGGESTION_TIMEZONE` (по умолчанию 7) |
| `MANAGER_WEEKLY_HOUR` / `MANAGER_WEEKLY_MINUTE` | Понедельник: недельный отчёт + график (по умолчанию 8:30) |
| `MANAGER_MONTHLY_HOUR` / `MANAGER_MONTHLY_MINUTE` | 1-е число: месячный отчёт + график (по умолчанию 9:00) |

## Формат утренней сводки

1. Заголовок периода (календарные сутки в таймзоне отчёта).
2. KPI заказов: готово / сбой / в работе + возраст старейшего активного.
3. Доставка: `delivery_status=failed`, попытки отправки.
4. Блок «Внимание» (до 5 пунктов): failed, печать, stuck по SLA.
5. Продукт: топ тема, custom_theme, новые пользователи.
6. Экономика: тестовые оплаты за период, median cost/книга из `order_cost_facts`.
7. Поддержка: `reported_problem`, новые треды.

Статусы в заголовке: 🟢 нет критичных SLA · 🟡 есть предупреждения · 🔴 есть нарушения SLA.

## Словарь метрик

### Заказы

| Метрика | Определение |
| --- | --- |
| `orders_done` | `status=done`, `updated_at` в периоде (приближение «завершено вчера») |
| `orders_failed` | `status=failed`, `updated_at` в периоде |
| `orders_in_flight` | `status` ∈ pending, generating_text, generating_images, building_pdf |
| `oldest_in_flight` | min(`updated_at`) среди in_flight |
| `time_to_done` | `updated_at - created_at` для done (медиана за период) |

### Классификация заказа

| Поле | Значения |
| --- | --- |
| `book_format` | `mini` (4 стр.), `full` (большая книга) |
| `book_basis` | `free`, `single`, `subscription`, `balance`, `gift` |

### Платежи

| Метрика | Определение |
| --- | --- |
| `revenue_test` | sum(`amount_minor`) где `status=paid` и `is_test=true` |
| `revenue_live` | то же с `is_test=false` |
| `payments_count` | число оплат за период |

### Поддержка

| Метрика | Определение |
| --- | --- |
| `support_problems` | `client_threads.reported_problem=true` |
| `support_active` | `client_threads.is_active=true` |

### Печать

| Метрика | Определение |
| --- | --- |
| `print_open` | `print_requests.state` ∉ {closed, cancelled} — пока используем sent/failed/sending |
| `print_stale` | `state=sent` и `updated_at` старше 48ч без смены состояния |

### Себестоимость

| Метрика | Определение |
| --- | --- |
| `cost_per_book_median` | median(`total_cost`) из `order_cost_facts` за done-заказы периода |
| Источник | Ночной job `sync_order_costs` (Langfuse traces по `session_id=order_id`) |

## SLA-пороги (конфиг в коде `app/reporting/sla.py`)

| Условие | Порог | Уровень |
| --- | --- | --- |
| `pending` | > 30 мин от `updated_at` | warning |
| Любой `generating_*` | > 2 ч от `updated_at` | warning |
| `generating_*` | > 6 ч | critical |
| `delivery_status=failed` | любой при `status=done` | warning |
| `delivery_attempts` | ≥ 3 | warning |
| `failed` новых за 1 ч | > 3 | critical (алерт) |
| Заявка печати `sent` | > 48 ч | warning |

## События заказа (`order_events`)

Типы записей:

- `status` — смена `OrderStatus`
- `delivery` — смена `DeliveryStatus`
- `error` — код ошибки при failed
- `note` — прочее (таймаут worker и т.д.)

Используются в `/stats order` и для уточнения SLA после внедрения истории.

## Недельный и месячный отчёт

1. Текст с итогами и **сравнением с прошлым периодом** (готово / сбой / семьи / тест-выручка).
2. PNG-график ([Plotly](https://plotly.com/python/) + Kaleido) в том же треде — два ряда: книги (столбцы), семьи и выручка (линии):
   - **Неделя** — столбцы по дням (готово / сбой), линии: новые пользователи и тестовая выручка (₽).
   - **Месяц** — столбцы по недельным отрезкам внутри месяца (подписи «Нед 1» …).

График удобно переслать в презентацию или вставить в отчёт для стейкхолдеров.

## Расписание Celery Beat

| Задача | Расписание |
| --- | --- |
| `send_daily_manager_digest` | ежедневно `MANAGER_DIGEST_HOUR:00` |
| `send_weekly_manager_report` | понедельник `MANAGER_WEEKLY_HOUR:MINUTE` — **прошлая** пн–вс |
| `send_monthly_manager_report` | 1-го числа `MANAGER_MONTHLY_HOUR:MINUTE` — **прошлый** календарный месяц |
| `check_ops_alerts` | каждые 15 мин (failed spike + stuck) |
| `sync_order_costs` | ежедневно 04:00 |

## Команды бота

Только для `MANAGER_ADMIN_IDS` в треде сводки менеджерского чата:

1. `/stats` — меню с кнопками: **Сегодня**, **Неделя**, **Месяц**, **Карточка заказа**, **Карточка пользователя**.
2. Для карточек бот попросит UUID или Telegram ID; можно отменить кнопкой **Отмена**.

Текстовые аргументы (`/stats today`, `/stats order <uuid>` и т.д.) по-прежнему работают как быстрый ввод.

Ответ уходит в тред `MANAGER_DIGEST_THREAD_ID` (или в тот же чат для ЛС).

Маркетинговая рассылка — **`/ad` у менеджер-бота в треде сводки**. В ЛС клиентам сообщение приходит от **клиентского** бота. Beat-сводки отправляет менеджер-бот в тот же тред.