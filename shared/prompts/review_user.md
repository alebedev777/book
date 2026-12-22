Имя героя: {{child_name}}
Возраст слушателя: {{age_hint}}
Страниц: {{page_count}}
Назначение: {{purpose_block}}
Регистр: {{register_block}}

=== Запрос и обязательные факты ===
{{client_block}}
{{narrative_block}}
{{meaning_block}}

=== Принятая история и общий мир ===
{{situation_json}}
=== План страниц ===
{{spine_json}}

=== Готовый текст ===
{{prose_json}}
Если требуется исправить формат предыдущей оценки, учти замечание — {{review_feedback}}
{{edit_scope}}
Замечания ко всей книге — {{book_warnings}}. Если для исправления достаточно уточнить формулировку, укажи страницу и точную правку.
Единственный источник поля source в facts — следующие дословные слова родителя:
<parent_request>{{parent_request}}</parent_request>
Замечания автоматической проверки по номерам страниц — {{page_warnings}}. Если их можно устранить локально, исправь эту страницу в replacement. Лимит {{max_words}} слов. Все оценки и цитаты дай по итоговому тексту.
Если parent_request пуст, верни facts: []. Иначе верни в facts одну пару коротких дословных фрагментов для главного обстоятельства запроса. Каждый фрагмент — непрерывная подстрока из 2–6 слов или короче, без склейки, многоточий и изменения регистра. При подмене ситуации отклони brief_fidelity. Фоновые подробности не обязаны появляться на странице.
Перед отправкой сверь ответ с образцом. Даже при отказе заполни отдельно criteria, child_editor, sequence_editor, meaning_editor и вердикт по каждой из {{page_count}} страниц. Не сокращай одинаковые блоки.
{
  "premise_ok":true,"ok":true,"repair":"none","book":"событие, страницы, оценка",
  "facts":[{"source":"фрагмент заявки","page":1,"quote":"фрагмент страницы"}],
  "criteria":{
    "interest":{"ok":true,"reason":"эпизод"},
    "agency":{"ok":true,"reason":"эпизод"},
    "causality":{"ok":true,"reason":"эпизод"},
    "ending":{"ok":true,"reason":"эпизод"},
    "non_didactic":{"ok":true,"reason":"эпизод"},
    "brief_fidelity":{"ok":true,"reason":"эпизод"},
    "visual_consistency":{"ok":true,"reason":"эпизод"}
  },
  "child_editor":{
    "interest":{"ok":true,"reason":"эпизод"},
    "agency":{"ok":true,"reason":"эпизод"},
    "causality":{"ok":true,"reason":"эпизод"},
    "ending":{"ok":true,"reason":"эпизод"},
    "non_didactic":{"ok":true,"reason":"эпизод"},
    "brief_fidelity":{"ok":true,"reason":"эпизод"},
    "visual_consistency":{"ok":true,"reason":"эпизод"}
  },
  "sequence_editor":{
    "continuity":{"ok":true,"reason":"связь сцен"},
    "pacing":{"ok":true,"reason":"темп"},
    "motivation":{"basis_page":1,"scene_page":2,"reason":"что знал и почему выбрал","ok":true},
    "setup":{"basis_page":1,"scene_page":2,"reason":"подсказка и решающее применение","ok":true},
    "emotional_payoff":{"basis_page":1,"scene_page":{{page_count}},"reason":"что было важно и как герой отозвался","ok":true}
  },
  "meaning_editor":{
    "meaning_in_action":{"ok":true,"reason":"эпизод"},
    "emotional_safety":{"ok":true,"reason":"эпизод"},
    "parent_value":{"ok":true,"reason":"эпизод"},
    "age_fit":{"ok":true,"reason":"эпизод"},
    "conversation_potential":{"ok":true,"reason":"эпизод"}
  },
  "pages":[{"page":1,"ok":true,"problem":"","fix":"","replacement":""}],
  "adult_note":""
}
