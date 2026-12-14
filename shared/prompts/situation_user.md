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

=== Выбранный замысел ===
{{concept_json}}
=== Замечания к предыдущему плану ===
{{feedback_json}}
Перед ответом проверь: characters содержит только строки; длина moves от {{min_moves}} до {{page_count}}. Не добавляй отдельные ходы для экспозиции и эпилога сверх этого предела. Верни:
{
  "hero_want":"желание героя", "obstacle":"препятствие", "stakes":"почему ему важно",
  "turn":"подготовленный поворот", "ending":"завершение личного дела",
  "characters":["имя и роль"],
  "places":[{"id":"place_1","name":"место","appearance":"stable English description"}],
  "props":[{"id":"prop_1","name":"предмет","appearance":"stable English description"}],
  "moves":[{"action":"событие","because":"почему оно случилось","consequence":"что теперь изменилось"}]
}
