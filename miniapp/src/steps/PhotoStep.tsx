import { PhotoPicker } from "../PhotoPicker";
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
      <div className="hero-photo-card">
        <PhotoPicker photoUrl={photoUrl} alt="Фото ребёнка" onPhoto={(file) => {
          onPhoto(file);
          onConsent(false);
        }} />
        <div className="person-photo-note">
          <strong>Главный герой — ваш ребёнок</strong>
          <p>Выберите фото, где хорошо видно лицо. По нему мы создадим образ для сказки.</p>
        </div>
      </div>
      <ConsentCheckbox checked={consent} onChange={onConsent} />
    </div>
  );
}
