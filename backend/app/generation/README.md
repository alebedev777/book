# `app/generation`

Всё, что ходит в модели и собирает медиа книги. Текст сюжета — в [`story/`](../story/).

## Куда идти по задаче

| Задача | Пакет | Модуль |
|--------|--------|--------|
| Клиент OpenAI, ключ, base URL | `llm/` | `openai_client` |
| Профиль моделей на заказ (mini/full) | `llm/` | `model_profile` |
| Промпты Langfuse / fallback | `llm/` | `prompts` |
| JSON-chat, `complete_json` | `llm/` | `llm_json` |
| Модерация текста, инсайты для идей | `llm/` | `moderation`, `insights` |
| POST `/images`, референсы | `images/` | `transport` |
| Обложка, страница, cast sheet | `images/` | `generator` |
| Описание ребёнка с фото | `images/` | `vision` |
| Дизайн-система книги, cast для картинок | `art/` | `director` |
| Хелперы раскадровки / кадра | `art/` | `shape` |
| PDF | `render/` | `pdf_builder` |
| TTS + MP4 | `render/` | `book_video`, `reading_light` |

## Поток в worker

```mermaid
flowchart LR
  story[story.generate]
  llm[llm.llm_json]
  art[art.director]
  img[images.generator]
  pdf[render.pdf_builder]
  story --> llm
  art --> llm
  img --> images.transport
  img --> art
  pipeline[worker.pipeline] --> story
  pipeline --> art
  pipeline --> img
  pipeline --> pdf
```

## Импорты

Предпочитайте явные пути (проще grep):

```python
from app.generation.llm.llm_json import complete_json
from app.generation.images.generator import generate_page_image
from app.generation.art.director import direct_book
from app.generation.render.pdf_builder import build_pdf
```