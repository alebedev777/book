import { ConsentCheckbox } from "../legal/consent";

export function PhotoStep({
  photoUrl,
  consent,
  onPhoto,
  onConsent,
}: {
  photoUrl: string | null;
  consent: boolean;
  onPhoto: (file: File | null) => void;
  onConsent: (next: boolean) => void;
}) {
  return (
    <div className="photo-step">
      <div className="photo-stage">
        <div className="art-fallback" />
        {photoUrl && (
          <div className="photo-hero">
            <img src={photoUrl} alt="Фото ребёнка" />
          </div>
        )}
        <div className="photo-bar">
          <label className="photo-btn">
            {photoUrl ? "Заменить фото" : "Добавить фото"}
            <input type="file" accept="image/*" onChange={(event) => onPhoto(event.target.files?.[0] ?? null)} />
          </label>
          <p>Лицо крупно, при дневном свете, без фильтров</p>
        </div>
      </div>
      <ConsentCheckbox checked={consent} onChange={onConsent} />
    </div>
  );
}
