Собери макет книги.
Сначала проверь причинную последовательность плана. Для каждой страницы выбери один момент, который изменился относительно предыдущей, и одну видимую деталь, подготавливающую следующий ход. В поле scene укажи по-английски конкретное действие, это изменение и визуальную информацию сверх текста; не пересказывай страницу и не добавляй буквальную мораль. Если предыдущей страницы нет, начни с наблюдаемого напряжения или вопроса. Если страница последняя, закрой дугу конкретным состоянием героя и мира.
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
      "scene": "English art direction with FOCAL ACTION, VISIBLE CHANGE, TEXT–IMAGE GAP, and PAGE-TURN CLUE",
      "prop_state": "state of the locked props in unambiguous English"
    }
  ]
}
