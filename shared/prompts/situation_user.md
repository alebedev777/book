Собери карточку случая.
Число страниц будущей книги: {{page_count}}
Число ходов: {{move_count}}
Имя ребёнка, от которого созвучие героя: {{child_name}}
Возраст: {{age_hint}}

=== Регистр ===
{{register_block}}

{{client_block}}

=== Тема ===
{{narrative_block}}

Верни только JSON. В moves ровно {{move_count}} ходов, в порядке темы.
{
  "place": "одно место",
  "thing": "вещь по-русски, однозначно",
  "thing_en": "the same object, short and unambiguous",
  "other_name": "",
  "other_who": "",
  "other_thing_en": "",
  "moves": ["ход 1 сегодняшними словами"],
  "speech": "кто говорит и какого объёма разговор, без номеров страниц",
  "child_line": "одна фраза героя, которую можно сказать дома"
}
