Собери макет книги.
Возраст героя: {{age}}
Стиль рисунка: {{style}}
Число страниц: {{page_count}}

=== Описание героя по фото ===
{{character_bible}}

=== Карточка вещей ===
{{situation_json}}

=== Текст ===
{{story_json}}

В pages ровно {{page_count}} объектов, номера с 1. В light_by_page ровно {{page_count}} строк, по одной на страницу.

Верни только JSON:
{
  "palette": ["пять цветов по-английски"],
  "light_by_page": ["свет страницы 1"],
  "cover_scene": "English art direction of the story's turn, 2–4 sentences, no letters",
  "pages": [
    {
      "page": 1,
      "camera": "one camera for this page",
      "scene": "English art direction of one living moment",
      "prop_state": "state of the locked props in unambiguous English"
    }
  ]
}
