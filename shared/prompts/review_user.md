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

=== Принятая история и общий мир ===
{{situation_json}}
=== План страниц ===
{{spine_json}}

=== Готовый текст ===
{{prose_json}}
Единственный источник поля source в facts — следующие дословные слова родителя:
<parent_request>{{parent_request}}</parent_request>
{{evidence_feedback}}
Сверь каждую существенную деталь слов родителя (кто, чего хочет, предмет, обстоятельство, граница) с готовым текстом. Для подтверждённых деталей в facts дай дословный фрагмент слов родителя, номер страницы и дословную цитату именно из прозы. При потере или подмене детали отклони brief_fidelity и укажи пропуск. Если родитель не описал случай, facts пуст.
Верни все блоки критериев и вердикт по каждой из {{page_count}} страниц:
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
  "pages":[{"page":1,"ok":true,"problem":"","fix":""}],
  "adult_note":""
}
