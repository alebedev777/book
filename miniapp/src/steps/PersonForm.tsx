import { useRef, useState } from "react";
import type { NearPerson } from "../apiTypes";
import type { PersonInput } from "../childContext";
import { useObjectUrl } from "../useObjectUrl";
import { WideComposeField } from "../WideComposeField";

const ROLES = ["Мама", "Папа", "Брат", "Сестра", "Бабушка", "Дедушка", "Друг", "Подруга", "Собака", "Кошка", "Воспитатель", "Другой"];
const FREQUENCY = { daily: "Каждый день", sometimes: "Иногда", rarely: "Редко" } as const;

export function PersonForm({ person, onSave, onCancel, cancelLabel = "Отмена", loading }: {
  person: NearPerson | null;
  onSave: (id: string, values: PersonInput, photo: File | null) => void;
  onCancel: () => void;
  cancelLabel?: string;
  loading: boolean;
}) {
  const [id] = useState(() => person?.id ?? crypto.randomUUID());
  const [role, setRole] = useState(person ? ROLES.includes(person.role) ? person.role : "Другой" : "");
  const [customRole, setCustomRole] = useState(person && !ROLES.includes(person.role) ? person.role : "");
  const [name, setName] = useState(person?.name ?? "");
  const [description, setDescription] = useState(person?.description ?? "");
  const [frequency, setFrequency] = useState<NearPerson["frequency"]>(person?.frequency ?? "daily");
  const [photo, setPhoto] = useState<File | null>(null);
  const [removePhoto, setRemovePhoto] = useState(false);
  const photoInput = useRef<HTMLInputElement>(null);
  const photoUrl = useObjectUrl(photo);
  const preview = photoUrl || (!removePhoto ? person?.photo_url : null);
  const finalRole = role === "Другой" ? customRole.trim() : role;
  const nameLabel = role === "Собака" || role === "Кошка" ? "Кличка" : role === "Другой" ? "Имя или кличка" : "Имя";

  return <fieldset className="child-context person-form" disabled={loading}>
    <div className="person-identity">
      <label>Кто это?
        <select value={role} onChange={(event) => setRole(event.target.value)}>
          <option value="" disabled>Выберите</option>
          {ROLES.map((item) => <option key={item} value={item}>{item}</option>)}
        </select>
      </label>
      <label>{nameLabel}<input value={name} maxLength={100} onChange={(event) => setName(event.target.value)} placeholder={nameLabel} /></label>
    </div>
    {role === "Другой" && <label>Роль<input value={customRole} maxLength={60} onChange={(event) => setCustomRole(event.target.value)} placeholder="Например, тренер" /></label>}
    <section className="person-photo" aria-label="Фото близкого">
      <div className="person-photo-control">
        <button type="button" className={`person-photo-pick${preview ? " has-photo" : ""}`} aria-label={preview ? "Заменить фото" : "Добавить фото"}
          onClick={() => photoInput.current?.click()}>
          {preview ? <img src={preview} alt="Фото близкого" /> : <PhotoIcon />}
          <span>{preview ? "Заменить" : "Фото"}</span>
        </button>
        {preview && <button type="button" className="person-photo-remove" aria-label="Удалить фото" onClick={() => {
          setPhoto(null); setRemovePhoto(true);
          if (photoInput.current) photoInput.current.value = "";
        }}>×</button>}
      </div>
      <div className="person-photo-note"><strong>Знакомый образ в сказке</strong>
        <p>Добавляя фото, вы разрешаете использовать его в иллюстрациях. Можно без фото.</p>
      </div>
      <input ref={photoInput} type="file" accept="image/*" hidden onChange={(event) => {
        const selected = event.target.files?.[0];
        if (selected) { setPhoto(selected); setRemovePhoto(false); }
      }} />
    </section>
    <WideComposeField id={`person-description-${id}`} label="Описание" value={description}
      onChange={setDescription} maxLength={600} rows={3}
      placeholder="Как выглядит, какой характер, что важно знать. Напишите или расскажите голосом." />
    <section className="context-group"><h2>Как часто рядом?</h2><div className="context-chips">{Object.entries(FREQUENCY).map(([key, title]) =>
      <button type="button" key={key} aria-pressed={frequency === key} onClick={() => setFrequency(key as NearPerson["frequency"])}>{title}</button>)}</div></section>
    <div className="person-form-actions">
      <button type="button" className="ghost" onClick={onCancel}>{cancelLabel}</button>
      <button type="button" className="primary" disabled={loading || !finalRole || !name.trim()} onClick={() => onSave(id, {
        role: finalRole, name: name.trim(), description: description.trim(), frequency, in_stories: true,
        photo_consent: Boolean(preview), remove_photo: removePhoto,
      }, photo)}>{loading ? "Сохраняем…" : person ? "Сохранить" : "Добавить"}</button>
    </div>
  </fieldset>;
}

function PhotoIcon() {
  return <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path d="M8 6 9.5 4h5L16 6h3a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h3Z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
    <circle cx="12" cy="13" r="3.5" stroke="currentColor" strokeWidth="1.5" />
  </svg>;
}
