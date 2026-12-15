Имя героя: {{child_name}}
Возраст слушателя: {{age_hint}}
Страниц: {{page_count}}
Назначение: {{purpose_block}}
Регистр: {{register_block}}

=== Запрос и обязательные факты ===
{{client_block}}
{{narrative_block}}
{{meaning_block}}

=== Внешность и одежда героя ===
{{character_bible}}

=== История и общий мир ===
{{situation_json}}
=== Замечания к предыдущей попытке ===
{{feedback_json}}
Верни ровно {{page_count}} страниц с номерами от 1.
Номера событий по страницам уже рассчитаны: {{page_moves}}. На странице N развивай только событие на позиции N. Если ход занимает две страницы, покажи выбор и его последствие. Используй все позиции.
{
  "title":"название", "hero_name":"{{child_name}}", "pause_page":null,
  "pages":[{
    "page":1,"move":1,"action":"событие","because":"причина","change":"что меняется для героя или читателя",
    "illustration":"что сообщает рисунок","location_id":"place_1","prop_ids":["prop_1"],
    "prop_state":"состояние предметов","names_on_page":["{{child_name}}"],"speech":false
  }]
}
