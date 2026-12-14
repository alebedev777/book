Собери макет книги.
Возраст героя: {{age}}
Стиль рисунка: {{style}}
Число страниц: {{page_count}}

=== Описание героя по фото ===
{{character_bible}}

=== Состав, id из него и только они ===
{{cast_json}}

=== Общий мир ===
{{situation_json}}

=== Принятый план событий и рисунков ===
{{spine_json}}

=== Текст ===
{{story_json}}

В pages ровно {{page_count}} объектов, номера с 1. В light_by_page ровно {{page_count}} строк, по одной на страницу.

Верни только JSON:
{
  "palette": ["пять цветов по-английски"],
  "light_by_page": ["свет страницы 1"],
  "cover_scene": "English art direction of the story's turn, 2–4 sentences, no letters",
  "cover_camera": "where this cover is seen from, and what must be readable",
  "cover_in_frame": ["hero"],
  "pages": [
    {
      "page": 1,
      "camera": "the viewpoint this page's event needs",
      "in_frame": ["hero"],
      "scene": "English art direction of one living moment",
      "prop_state": "state of the locked props in unambiguous English"
    }
  ]
}
