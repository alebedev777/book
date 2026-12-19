Имя героя: {{child_name}}
Возраст слушателя: {{age_hint}}
Страниц: {{page_count}}
Назначение: {{purpose_block}}
Регистр: {{register_block}}

=== Запрос и обязательные факты ===
{{client_block}}
{{narrative_block}}
{{meaning_block}}

=== Выбранный замысел ===
{{concept_json}}
Проверь, что у каждого действия есть причина и новое последствие. Подготовь каждую деталь развязки раньше, исключи подмену мотива и исправь разрывы до ответа.
Проверь каждый элемент moves, включая последний. Заполни все три поля action, because и consequence. В characters оставь только строки. Уложись в {{min_moves}}–{{page_count}} ходов вместе с началом и концом.
{
  "hero_want":"желание героя", "obstacle":"препятствие", "stakes":"почему ему важно",
  "turn":"подготовленный поворот", "ending":"завершение личного дела",
  "characters":["имя и роль"],
  "places":[{"id":"place_1","name":"место","appearance":"stable English description"}],
  "props":[{"id":"prop_1","name":"предмет","appearance":"stable English description"}],
  "moves":[{"action":"событие","because":"почему оно случилось","consequence":"что теперь изменилось"}]
}
