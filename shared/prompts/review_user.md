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
  "ok":true,"repair":"none","book":"редакторский диагноз с опорой на события",
  "facts":[{"source":"фрагмент заявки","page":1,"quote":"фрагмент страницы"}],
  "criteria":{
    "interest":{"ok":true,"reason":"конкретное основание"},
    "agency":{"ok":true,"reason":"конкретное основание"},
    "causality":{"ok":true,"reason":"конкретное основание"},
    "ending":{"ok":true,"reason":"конкретное основание"},
    "non_didactic":{"ok":true,"reason":"конкретное основание"},
    "brief_fidelity":{"ok":true,"reason":"конкретное основание"},
    "visual_consistency":{"ok":true,"reason":"конкретное основание"}
  },
  "child_editor":{
    "interest":{"ok":true,"reason":"конкретное основание"},
    "agency":{"ok":true,"reason":"конкретное основание"},
    "causality":{"ok":true,"reason":"конкретное основание"},
    "ending":{"ok":true,"reason":"конкретное основание"},
    "non_didactic":{"ok":true,"reason":"конкретное основание"},
    "brief_fidelity":{"ok":true,"reason":"конкретное основание"},
    "visual_consistency":{"ok":true,"reason":"конкретное основание"}
  },
  "sequence_editor":{"continuity":{"ok":true,"reason":"страницы и наблюдение"},"pacing":{"ok":true,"reason":"страницы и наблюдение"}},
  "meaning_editor":{
    "meaning_in_action":{"ok":true,"reason":"конкретное основание"},
    "emotional_safety":{"ok":true,"reason":"конкретное основание"},
    "parent_value":{"ok":true,"reason":"конкретное основание"},
    "age_fit":{"ok":true,"reason":"конкретное основание"},
    "conversation_potential":{"ok":true,"reason":"конкретное основание"}
  },
  "pages":[{"page":1,"ok":true,"problem":"","fix":"","replacement":""}],
  "adult_note":""
}
