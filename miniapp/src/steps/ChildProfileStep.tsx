import { useState } from "react";
import type { ChildProfile } from "../apiTypes";

type Group = { key: keyof ChildProfile; title: string; options: string[] };
const MAIN: Group[] = [
  { key: "interests", title: "Что любит ребёнок?", options: ["Животные", "Машинки", "Космос", "Рисование", "Музыка", "Природа", "Супергерои", "Динозавры"] },
  { key: "avoid", title: "Чего лучше не добавлять в сказки?", options: ["Громкие звуки", "Темнота", "Врачи", "Разлука", "Монстры", "Болезнь", "Смерть"] },
];
const EXTRA: Group[] = [
  { key: "temperament", title: "Что чаще всего замечаете?", options: ["Любит движение", "Любит спокойные занятия", "Тонко чувствует", "Сначала присматривается", "Любит решать сам", "Легко знакомится"] },
  { key: "calming", title: "Что помогает успокоиться?", options: ["Объятия", "Тишина", "Шутка", "Понятный план", "Сказка", "Вода", "Любимая игрушка"] },
  { key: "life_events", title: "Что сейчас в жизни?", options: ["Садик", "Новый брат или сестра", "Переезд", "Ссоры", "Болезнь", "Утрата", "Ничего особенного"] },
];

export function ChildProfileStep({ profile, onChange, onSkip, loading }: {
  profile: ChildProfile; onChange: (profile: ChildProfile) => void; onSkip: () => void; loading: boolean;
}) {
  const group = (item: Group) => <ProfileGroup key={item.key} group={item} values={profile[item.key]}
    onChange={(values) => onChange({ ...profile, [item.key]: values })} />;
  return <fieldset className="child-context" disabled={loading}>
    <p className="quiet">Выберите то, что подходит. Все ответы необязательны.</p>
    {MAIN.map(group)}
    <details className="context-more"><summary>Ещё немного о ребёнке</summary>
      <p className="quiet">Характер, поддержка и события в жизни — только если хотите рассказать.</p>
      {EXTRA.map(group)}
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
    <div className="context-chips">{[...group.options, ...values.filter((value) => !group.options.includes(value))].map((value) =>
      <button type="button" key={value} aria-pressed={values.includes(value)} onClick={() => toggle(value)}>{value}</button>)}
      <button type="button" aria-expanded={adding} onClick={() => setAdding(!adding)}>+ Свой вариант</button>
    </div>
    {adding && <div className="context-custom"><input aria-label={`${group.title} — свой вариант`} placeholder="Свой вариант" value={custom} maxLength={100}
      onChange={(event) => setCustom(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); event.stopPropagation(); add(); } }} />
      <button type="button" disabled={!custom.trim()} onClick={add}>Добавить</button></div>}
  </section>;
}
