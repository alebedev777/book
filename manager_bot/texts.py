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

__all__ = ["PARSE_MODE"]