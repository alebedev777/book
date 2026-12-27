import { useState } from "react";
import type { ChildProfile } from "../api/apiTypes";

type Group = { key: Exclude<keyof ChildProfile, "avoid" | "personal_detail">; title: string; hint: string; options: string[] };
const MAIN: Group[] = [
  {
    key: "interests", title: "Чем сейчас увлечён ребёнок?",
    hint: "Добавьте свой пример. Может быть, ребёнок строит станции для поездов или ищет улиток после дождя?",
    options: ["Животные", "Динозавры", "Космос", "Машины и поезда", "Волшебство", "Природа", "Рисование", "Музыка", "Конструкторы", "Спорт"],
  },
  {
    key: "family_rituals", title: "Что вы любите делать вместе?",
    hint: "Вспомните маленькую традицию, которой ребёнок всегда ждёт.",
    options: ["Готовим завтрак", "Строим из подушек", "Придумываем смешные слова", "Гуляем и ищем находки"],
  },
];
const EXTRA: Group[] = [
  {
    key: "temperament", title: "Как ребёнок любит играть?",
    hint: "Вспомните, что он делает, когда затевает игру сам.",
    options: ["Придумывает правила", "Собирает команду", "Замечает мелочи", "Всех смешит", "Мастерит своими руками", "Придумывает истории"],
  },
  {
    key: "new_places", title: "Как ребёнок осваивается в новом месте?",
    hint: "Например, на площадке, где ещё никого не знает.",
    options: ["Сначала наблюдает", "Задаёт много вопросов", "Сразу пробует", "Ищет знакомого взрослого", "Каждый раз по-разному"],
  },
  {
    key: "setbacks", title: "Что делает, если сразу не получается?",
    hint: "Представьте, что башня из кубиков снова упала. Что обычно бывает дальше?",
    options: ["Пробует ещё раз", "Зовёт на помощь", "Сердится", "Просит не мешать", "Ищет другой способ", "Отвлекается и возвращается позже"],
  },
  {
    key: "calming", title: "Что помогает ребёнку, когда ему трудно?",
    hint: "Может, у вас есть свои слова или жест, от которых становится спокойнее?",
    options: ["Объятия", "Близкий рядом", "Спокойное место", "Шутка", "Понятный план", "Любимая игрушка", "Чтение вместе"],
  },
  {
    key: "life_events", title: "Что нового в жизни ребёнка?",
    hint: "Расскажите о переменах, если хотите. Тему каждой книги вы выбираете отдельно.",
    options: ["Начал ходить в садик", "Пошёл в школу", "Новый брат или сестра", "Переезд", "Новое занятие", "Ничего особенного"],
  },
];

export function ChildProfileStep({ profile, onChange, onSkip, loading, editing }: {
  profile: ChildProfile; onChange: (profile: ChildProfile) => void; onSkip: () => void; loading: boolean; editing?: boolean;
}) {
  const group = (item: Group) => <ProfileGroup key={item.key} group={item} values={profile[item.key]}
    onChange={(values) => onChange({ ...profile, [item.key]: values })} />;
  const answered = EXTRA.filter(({ key }) => profile[key].length > 0).length + (profile.personal_detail.trim() ? 1 : 0);
  return <fieldset className="child-context" disabled={loading}>
    <p className="profile-intro">Нам хочется, чтобы ребёнок узнал себя в герое. Чем подробнее вы расскажете, как он играет, шутит и пробует новое, тем точнее мы сможем передать его характер.</p>
    {MAIN.map(group)}
    <details className="context-more">
      <summary>Ещё немного о ребёнке
        <span className="context-count">{answered ? `Ответили на ${answered} из ${EXTRA.length + 1} вопросов` : "Любимые фразы, привычки и поддержка в трудные моменты"}</span>
      </summary>
      <p className="quiet">Если вы захотите обсудить с ребёнком что-то трудное, мы сможем показать в сказке, как он обычно реагирует и что помогает именно ему.</p>
      <section className="context-group">
        <h2><label htmlFor="personal-detail">Есть ли у ребёнка любимая фраза или забавная привычка?</label></h2>
        <p className="context-hint" id="detail-hint">Можно рассказать один короткий случай своими словами.</p>
        <textarea id="personal-detail" aria-describedby="detail-hint" rows={3} maxLength={300}
          placeholder="Перед каждым прыжком шепчет «Три, два, один… ракета!»"
          value={profile.personal_detail} onChange={(event) => onChange({ ...profile, personal_detail: event.target.value })} />
      </section>
      {EXTRA.map(group)}
    </details>
    {!editing && <button type="button" className="ghost" onClick={onSkip}>Пропустить</button>}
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
    {adding && <div className="context-custom"><input autoFocus aria-label={`${group.title} — свой вариант`} placeholder="Свой вариант" value={custom} maxLength={160}
      onChange={(event) => setCustom(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); event.stopPropagation(); add(); } }} />
      <button type="button" disabled={!custom.trim()} onClick={add}>Добавить</button></div>}
  </section>;
}
