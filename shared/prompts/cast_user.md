Собери состав книги.
Возраст героя: {{age}}
Число страниц: {{page_count}}
Имя героя: {{hero_name}}

=== Внешность героя, её нельзя подменить ===
{{character_bible}}

=== Карточка ===
{{situation_json}}

=== Текст ===
{{story_json}}

Верни только JSON:
{
  "people": [
    {
      "id": "hero",
      "source_person_id": null,
      "name": "имя героя как в тексте",
      "kind": "child",
      "who": "the child the book is about",
      "look": "the hero description, unchanged in meaning",
      "on_stage": true,
      "pages": [1]
    }
  ]
}
