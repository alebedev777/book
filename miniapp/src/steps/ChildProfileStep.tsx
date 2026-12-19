import { useState } from "react";
import type { ChildProfile } from "../apiTypes";

type Group = { key: keyof ChildProfile; title: string; hint: string; options: string[] };
const MAIN: Group[] = [{
  key: "interests", title: "Что ребёнок любит делать?",
  hint: "Например, строит станции для поездов или ищет улиток после дождя.",
  options: ["Животные", "Динозавры", "Космос", "Машины и поезда", "Волшебство", "Природа", "Рисование", "Музыка", "Конструкторы", "Спорт"],
},
  {
    key: "family_rituals", title: "Что у вас особенно хорошо получается вместе?",
    hint: "В сказке может появиться ваше любимое общее дело.",
    options: ["Готовим завтрак", "Строим из подушек", "Придумываем смешные слова", "Гуляем и ищем находки"],
  },
];
const EXTRA: Group[] = [
  {
    key: "new_places", title: "Как ребёнок осваивается в новом месте?",
    hint: "Выберите то, что вы замечали сами.",
    options: ["Сначала наблюдает", "Задаёт много вопросов", "Сразу пробует", "Ищет знакомого взрослого", "Каждый раз по-разному"],
  },
  {
    key: "calming", title: "Что помогает почувствовать себя лучше?",
    hint: "Знакомая поддержка тоже может стать частью истории.",
    options: ["Объятия", "Близкий рядом", "Спокойное место", "Шутка", "Понятный план", "Любимая игрушка", "Чтение вместе"],
  },
  {
    key: "avoid", title: "Какие темы и сцены не включать?",
    hint: "Только то, чего вы хотите избежать в тексте и иллюстрациях. Можно ничего не выбирать.",
    options: ["Страшные персонажи", "Погони и опасности", "Ссоры и драки", "Разлука с близкими", "Болезни и больницы", "Смерть и утрата"],
  },
  {
    key: "life_events", title: "Что нового в жизни ребёнка?",
    hint: "Если это сейчас важно. Тему самой книги вы выберете на следующем этапе.",
    options: ["Начал ходить в садик", "Пошёл в школу", "Новый брат или сестра", "Переезд", "Новое занятие", "Ничего особенного"],
  },
];

export function ChildProfileStep({ profile, onChange, onSkip, loading }: {
  profile: ChildProfile; onChange: (profile: ChildProfile) => void; onSkip: () => void; loading: boolean;
}) {
  const group = (item: Group) => <ProfileGroup key={item.key} group={item} values={profile[item.key]}
    onChange={(values) => onChange({ ...profile, [item.key]: values })} />;
  const extras = profile.temperament.length ? [...EXTRA, {
    key: "temperament" as const, title: "Что вы раньше отметили о характере",
    hint: "Эти детали сохранены в анкете. Любую можно убрать.", options: [],
  }] : EXTRA;
  const extraCount = extras.reduce((count, item) => count + profile[item.key].length, 0);
  return <fieldset className="child-context" disabled={loading}>
    <p className="quiet">Несколько деталей сделают сказку ближе ребёнку. Все ответы необязательны, их можно изменить позже.</p>
    {MAIN.map(group)}
    <details className="context-more"><summary>Ещё немного о ребёнке{extraCount > 0 && <span className="context-count">Выбрано: {extraCount}</span>}</summary>
      <p className="quiet">Привычная поддержка, события жизни и то, чего лучше избежать в книге.</p>
      {extras.map(group)}
    </details>
    <button type="button" className="ghost" onClick={onSkip}>Пропустить</button>
  </fieldset>;
}

function ProfileGroup({ group, values, onChange }: { group: Group; values: string[]; onChange: (values: string[]) => void }) {
  const [custom, setCustom] = useState("");
  const [adding, setAdding] = useState(false);
  function toggle(value: string) {
    if (values.includes(value)) onChange(values.filter((item) => item !== value));
    else if (values.length < 20) onChange(group.key === "life_events"
      ? value === "Ничего особенного" ? [value] : [...values.filter((item) => item !== "Ничего особенного"), value]
      : [...values, value]);
  }
  function add() {
    const value = custom.trim();
    if (value && !values.includes(value)) toggle(value);
    setCustom(""); setAdding(false);
  }
  return <section className="context-group" aria-label={group.title}>
    <h2>{group.title}</h2>
    <p className="context-hint">{group.hint}</p>
    <div className="context-chips">{[...group.options, ...values.filter((value) => !group.options.includes(value))].map((value) =>
      <button type="button" key={value} aria-pressed={values.includes(value)} onClick={() => toggle(value)}>{value}</button>)}
      <button type="button" aria-expanded={adding} onClick={() => setAdding(!adding)}>+ Свой вариант</button>
    </div>
    {adding && <div className="context-custom"><input autoFocus aria-label={`${group.title} — свой вариант`} placeholder="Свой вариант" value={custom} maxLength={100}
      onChange={(event) => setCustom(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); event.stopPropagation(); add(); } }} />
      <button type="button" disabled={!custom.trim()} onClick={add}>Добавить</button></div>}
  </section>;
}
