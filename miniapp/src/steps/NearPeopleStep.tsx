import { useState } from "react";
import type { NearPerson } from "../apiTypes";
import type { PersonInput } from "../childContext";
import { useObjectUrl } from "../useObjectUrl";

const ROLES = ["Мама", "Папа", "Брат", "Сестра", "Бабушка", "Дедушка", "Друг", "Подруга", "Собака", "Кошка", "Воспитатель"];
const FREQUENCY = { daily: "Каждый день", sometimes: "Иногда", rarely: "Редко" } as const;

export function NearPeopleStep({ people, editor, onEdit, onSave, onDelete, onSkip, loading }: {
  people: NearPerson[]; editor: NearPerson | "new" | null;
  onEdit: (person: NearPerson | "new" | null) => void;
  onSave: (id: string, values: PersonInput, photo: File | null) => void;
  onDelete: (id: string) => void; onSkip: () => void; loading: boolean;
}) {
  const [deleting, setDeleting] = useState<string | null>(null);
  if (editor) return <PersonForm key={editor === "new" ? "new" : editor.id}
    person={editor === "new" ? null : editor} onSave={onSave} onCancel={() => onEdit(null)} loading={loading} />;
  return <fieldset className="child-context" disabled={loading}>
    {!people.length && <div className="context-empty"><span aria-hidden="true">♡</span><h2>Пока никого не добавили</h2><p>Один близкий человек или любимый питомец — уже начало.</p></div>}
    {people.map((person) => <article className="person-card" key={person.id}>
      <div className="person-heading">{person.photo_url ? <img src={person.photo_url} alt="" /> : <span className="person-avatar" aria-hidden="true">{person.name.slice(0, 1)}</span>}
        <div><h2>{person.role}, {person.name}</h2><p>{FREQUENCY[person.frequency]} · {person.in_stories ? "Может быть в сказке" : "Не добавлять в сказки"}</p></div></div>
      {person.description && <p className="person-description">{person.description}</p>}
      {deleting === person.id ? <div className="person-actions"><span>Удалить карточку?</span><button type="button" onClick={() => { onDelete(person.id); setDeleting(null); }}>Удалить</button><button type="button" onClick={() => setDeleting(null)}>Оставить</button></div>
        : <div className="person-actions"><button type="button" onClick={() => onEdit(person)}>Изменить</button><button type="button" onClick={() => setDeleting(person.id)}>Удалить</button></div>}
    </article>)}
    <button type="button" className="ghost" onClick={() => onEdit("new")} disabled={people.length >= 20}>+ Добавить рядом</button>
    <p className="quiet">Вы сможете изменить этот список в карточке ребёнка. В сказку попадут только подходящие к её сюжету персонажи.</p>
    <button type="button" className="context-skip" onClick={onSkip}>Пропустить</button>
  </fieldset>;
}

function PersonForm({ person, onSave, onCancel, loading }: {
  person: NearPerson | null; onSave: (id: string, values: PersonInput, photo: File | null) => void;
  onCancel: () => void; loading: boolean;
}) {
  const [id] = useState(() => person?.id ?? crypto.randomUUID());
  const [role, setRole] = useState(person ? ROLES.includes(person.role) ? person.role : "Другой" : "");
  const [customRole, setCustomRole] = useState(person && !ROLES.includes(person.role) ? person.role : "");
  const [name, setName] = useState(person?.name ?? "");
  const [description, setDescription] = useState(person?.description ?? "");
  const [frequency, setFrequency] = useState<NearPerson["frequency"]>(person?.frequency ?? "daily");
  const [inStories, setInStories] = useState(person?.in_stories ?? true);
  const [photo, setPhoto] = useState<File | null>(null);
  const [consent, setConsent] = useState(Boolean(person?.photo_url));
  const [removePhoto, setRemovePhoto] = useState(false);
  const photoUrl = useObjectUrl(photo);
  const preview = photoUrl || (!removePhoto ? person?.photo_url : null);
  const finalRole = role === "Другой" ? customRole.trim() : role;
  return <fieldset className="child-context person-form" disabled={loading}>
    <section className="context-group"><h2>Кто это?</h2><div className="context-chips">{[...ROLES, "Другой"].map((item) =>
      <button type="button" key={item} aria-pressed={role === item} onClick={() => setRole(item)}>{item}</button>)}</div></section>
    {role === "Другой" && <label>Роль<input value={customRole} maxLength={60} onChange={(event) => setCustomRole(event.target.value)} placeholder="Например, тренер" /></label>}
    <label>Имя или кличка<input value={name} maxLength={100} onChange={(event) => setName(event.target.value)} placeholder="Как зовут?" /></label>
    <section className="person-photo"><h2>Фото</h2><p className="quiet">Поможет сделать персонажа узнаваемым. Можно добавить позже.</p>
      {preview && <img src={preview} alt="Предпросмотр фото близкого" />}
      <label className="photo-btn">{preview ? "Заменить фото" : "Загрузить фото"}<input type="file" accept="image/*" onChange={(event) => { setPhoto(event.target.files?.[0] ?? null); setRemovePhoto(false); setConsent(false); }} /></label>
      {preview && <button type="button" className="context-skip" onClick={() => { setPhoto(null); setRemovePhoto(true); setConsent(false); }}>Удалить фото</button>}
      <label className="context-check"><input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />Можно использовать фото в иллюстрациях</label>
      {preview && !consent && <p className="quiet">Без согласия карточка сохранится без фото.</p>}
    </section>
    <label>Описание<textarea value={description} maxLength={600} rows={3} onChange={(event) => setDescription(event.target.value)} placeholder="Например: папа, высокий, носит очки. Играет в машинки, редко бывает дома вечером." /><span className="quiet">Как выглядит, характер, что важно знать. 1–3 предложения.</span></label>
    <section className="context-group"><h2>Как часто рядом?</h2><div className="context-chips">{Object.entries(FREQUENCY).map(([key, title]) =>
      <button type="button" key={key} aria-pressed={frequency === key} onClick={() => setFrequency(key as NearPerson["frequency"])}>{title}</button>)}</div></section>
    <label className="context-check"><input type="checkbox" checked={inStories} onChange={(event) => setInStories(event.target.checked)} />Может появляться в сказках</label>
    <div className="person-form-actions"><button type="button" className="ghost" onClick={onCancel}>Отмена</button><button type="button" className="primary" disabled={!finalRole || !name.trim()} onClick={() => onSave(id, {
      role: finalRole, name: name.trim(), description: description.trim(), frequency, in_stories: inStories,
      photo_consent: consent, remove_photo: removePhoto || !consent,
    }, photo)}>{loading ? "Сохраняем…" : "Сохранить"}</button></div>
  </fieldset>;
}
