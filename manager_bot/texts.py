from app.messaging.constants import PARSE_MODE

BROADCAST_PROMPT = (
    "Отправьте текст и/или одно вложение: фото, видео, документ, аудио или голосовое.\n"
    "Форматирование Telegram (жирный, ссылки) сохранится."
)
BROADCAST_PREVIEW_HEADER = "Превью рассылки\nПроверьте сообщение и нажмите «Отправить клиентам»."
BROADCAST_EDIT_TEXT_PROMPT = "Пришлите новый текст (или подпись к медиа)."
BROADCAST_EDIT_MEDIA_PROMPT = "Пришлите новое медиа или голосовое. Текст можно изменить отдельной кнопкой."
BROADCAST_MEDIA_REMOVED = "Медиа убрано. Добавьте текст или новое вложение."
BROADCAST_EMPTY = "Нужен текст или вложение."
BROADCAST_CANCELLED = "Рассылка отменена."
BROADCAST_BUSY = "Уже идёт другая рассылка. Дождитесь завершения."
BROADCAST_SENDING = "Запускаем рассылку…"
BTN_BROADCAST_EDIT_TEXT = "Изменить текст"
BTN_BROADCAST_EDIT_MEDIA = "Изменить медиа"
BTN_BROADCAST_REMOVE_MEDIA = "Убрать медиа"
BTN_BROADCAST_SEND = "Отправить клиентам"
BTN_BROADCAST_CANCEL = "Отмена"

CMD_STATS_DESC = "Операционная статистика"
CMD_AD_DESC = "Рассылка клиентам"

STATS_MENU_HEADER = "Статистика: выберите действие кнопкой ниже."
STATS_PROMPT_ORDER = "Пришлите UUID заказа одним сообщением."
STATS_PROMPT_USER = "Пришлите числовой Telegram ID пользователя одним сообщением."
STATS_SENT_TODAY = "Сводка за сегодня отправлена в тред сводки."
STATS_SENT_TODAY_FAIL = "Не удалось отправить сводку за сегодня."
STATS_SENT_WEEK = "Недельный отчёт отправлен в тред сводки."
STATS_SENT_WEEK_FAIL = "Не удалось отправить недельный отчёт."
STATS_SENT_MONTH = "Месячный отчёт отправлен в тред сводки."
STATS_SENT_MONTH_FAIL = "Не удалось отправить месячный отчёт."
STATS_ORDER_NOT_FOUND = "Заказ не найден."
STATS_USER_NOT_FOUND = "Пользователь не найден."
STATS_BAD_ORDER_UUID = "Неверный UUID. Попробуйте снова или нажмите «Отмена»."
STATS_BAD_USER_ID = "Нужен числовой Telegram ID. Попробуйте снова или нажмите «Отмена»."
STATS_SESSION_EXPIRED = "Сессия истекла. Снова вызовите /stats."
STATS_CANCELLED = "Отменено."

BTN_STATS_TODAY = "Сегодня"
BTN_STATS_WEEK = "Неделя"
BTN_STATS_MONTH = "Месяц"
BTN_STATS_ORDER = "Карточка заказа"
BTN_STATS_USER = "Карточка пользователя"
BTN_STATS_CANCEL = "Отмена"
BTN_STATS_MENU = "Меню статистики"

__all__ = ["PARSE_MODE"]