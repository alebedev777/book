import { PhotoPicker } from "../ui/PhotoPicker";
import { ConsentCheckbox } from "../legal/consent";

export function PhotoStep({
  hero,
  photoUrl,
  consent,
  onPhoto,
  onConsent,
}: {
  hero?: string;
  photoUrl: string | null;
  consent: boolean;
  onPhoto: (file: File | null) => void;
  onConsent: (next: boolean) => void;
}) {
  return (
    <div className="photo-step">
      <div className="hero-photo-card">
        <PhotoPicker photoUrl={photoUrl} alt="Фото ребёнка" onPhoto={(file) => {
          onPhoto(file);
          onConsent(false);
        }} />
        <div className="person-photo-note">
          <strong>{hero || "Главный герой — ваш ребёнок"}</strong>
          <p>Выберите фото, где хорошо видно лицо.</p>
        </div>
      </div>
      {hero && <p className="quiet">Проверьте имя, возраст и фото. В бесплатном режиме после сохранения их нельзя изменить.</p>}
      <ConsentCheckbox checked={consent} onChange={onConsent} />
    </div>
  );
}
