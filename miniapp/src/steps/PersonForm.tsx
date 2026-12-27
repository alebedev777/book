import { useState } from "react";
import type { NearPerson } from "../api/apiTypes";
import type { PersonInput } from "../wizard/childContext";
import { useObjectUrl } from "../lib/useObjectUrl";
import { PhotoPicker } from "../ui/PhotoPicker";
import { WideComposeField } from "../ui/WideComposeField";

const ROLES = ["Мама", "Папа", "Брат", "Сестра", "Бабушка", "Дедушка", "Друг", "Подруга", "Собака", "Кошка", "Воспитатель", "Другой"];
const FREQUENCY = { daily: "Каждый день", sometimes: "Иногда", rarely: "Редко" } as const;

function isFrequency(value: string): value is NearPerson["frequency"] {
  return value in FREQUENCY;
}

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
  const [included, setIncluded] = useState(person?.in_stories ?? true);
  const [approved, setApproved] = useState(Boolean(person?.photo_url));
  const [photo, setPhoto] = useState<File | null>(null);
  const [removePhoto, setRemovePhoto] = useState(false);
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
      <PhotoPicker photoUrl={preview ?? null} alt="Фото близкого" onPhoto={(file) => {
        setPhoto(file); setRemovePhoto(!file); setApproved(false);
      }} />
      <div className="person-photo-note"><strong>Знакомый образ в сказке</strong>
        <p>Можно оставить только описание. При замене фото выберите образ заново.</p>
      </div>
    </section>
    <label className="check-line"><input type="checkbox" checked={included} onChange={e => setIncluded(e.target.checked)} />Разрешаю участие в сказках</label>
    {preview && <label className="check-line"><input type="checkbox" checked={approved} onChange={e => setApproved(e.target.checked)} />Разрешаю использовать фото в иллюстрациях</label>}
    {preview && !approved && !photo && <p>При сохранении фото будет удалено.</p>}
    <WideComposeField id={`person-description-${id}`} label="Описание" value={description}
      onChange={setDescription} maxLength={600} rows={3}
      placeholder="Например, с бабушкой считают красные машины по дороге в сад. Можно надиктовать." />
    <section className="context-group"><h2>Как часто рядом?</h2><div className="context-chips">{Object.entries(FREQUENCY).map(([key, title]) =>
      <button type="button" key={key} aria-pressed={frequency === key} onClick={() => { if (isFrequency(key)) setFrequency(key); }}>{title}</button>)}</div></section>
    <div className="person-form-actions">
      <button type="button" className="ghost" onClick={onCancel}>{cancelLabel}</button>
      <button type="button" className="primary" disabled={loading || (!!photo && !approved) || !finalRole || !name.trim()} onClick={() => onSave(id, {
        role: finalRole, name: name.trim(), description: description.trim(), frequency, in_stories: included,
        photo_consent: Boolean(preview && approved), remove_photo: removePhoto || !approved,
      }, photo)}>{loading ? "Сохраняем…" : person ? "Сохранить" : "Добавить"}</button>
    </div>
  </fieldset>;
}
