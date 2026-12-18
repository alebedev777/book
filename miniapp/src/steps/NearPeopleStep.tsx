import { useState } from "react";
import type { NearPerson } from "../apiTypes";
import type { PersonInput } from "../childContext";
import { PersonForm } from "./PersonForm";

const FREQUENCY = { daily: "Каждый день", sometimes: "Иногда", rarely: "Редко" } as const;

export function NearPeopleStep({ people, editor, onEdit, onSave, onDelete, onSkip, loading }: {
  people: NearPerson[]; editor: NearPerson | "new" | null;
  onEdit: (person: NearPerson | "new" | null) => void;
  onSave: (id: string, values: PersonInput, photo: File | null) => void;
  onDelete: (id: string) => void; onSkip: () => void; loading: boolean;
}) {
  const [deleting, setDeleting] = useState<string | null>(null);
  if (editor) return <PersonForm key={editor === "new" ? "new" : editor.id}
    person={editor === "new" ? null : editor} onSave={onSave}
    onCancel={() => onEdit(null)} loading={loading} />;
  if (!people.length) return <fieldset className="child-context" disabled={loading}>
    <p>Добавьте близкого человека или питомца, чтобы они могли появляться в сказках.</p>
    <p className="quiet">Это необязательно. Можно пропустить и заполнить позже в карточке ребёнка.</p>
    <button type="button" className="ghost" onClick={() => onEdit("new")}>Добавить близкого</button>
    <button type="button" className="context-skip" onClick={onSkip}>Продолжить без заполнения</button>
  </fieldset>;
  return <fieldset className="child-context" disabled={loading}>
    {people.map((person) => <article className="person-card" key={person.id}>
      <div className="person-heading">{person.photo_url ? <img src={person.photo_url} alt="" /> : <span className="person-avatar" aria-hidden="true">{person.name.slice(0, 1)}</span>}
        <div><h2>{person.role}, {person.name}</h2><p>{FREQUENCY[person.frequency]}</p></div></div>
      {person.description && <p className="person-description">{person.description}</p>}
      {deleting === person.id ? <div className="person-actions"><span>Удалить карточку?</span><button type="button" onClick={() => { onDelete(person.id); setDeleting(null); }}>Удалить</button><button type="button" onClick={() => setDeleting(null)}>Оставить</button></div>
        : <div className="person-actions"><button type="button" onClick={() => onEdit(person)}>Изменить</button><button type="button" onClick={() => setDeleting(person.id)}>Удалить</button></div>}
    </article>)}
    <button type="button" className="ghost" onClick={() => onEdit("new")} disabled={people.length >= 20}>+ Добавить ещё</button>
    <p className="quiet">Вы сможете изменить этот список в карточке ребёнка. В сказку попадут только подходящие к её сюжету персонажи.</p>
    <button type="button" className="context-skip" onClick={onSkip}>Пропустить</button>
  </fieldset>;
}
