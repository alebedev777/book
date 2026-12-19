import { useRef } from "react";

export function PhotoPicker({ photoUrl, alt, removeLabel = "Удалить фото", onPhoto }: {
  photoUrl: string | null;
  alt: string;
  removeLabel?: string | null;
  onPhoto: (file: File | null) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  return <div className="photo-picker">
    <button type="button" className={`photo-picker-tile${photoUrl ? " has-photo" : ""}`}
      aria-label={photoUrl ? "Заменить фото" : "Добавить фото"} onClick={() => input.current?.click()}>
      {photoUrl ? <img src={photoUrl} alt={alt} /> : <PhotoIcon />}
      <span>{photoUrl && <PhotoIcon />}{photoUrl ? "Заменить" : "Добавить фото"}</span>
    </button>
    {photoUrl && removeLabel && <button type="button" className="photo-picker-remove" aria-label={removeLabel} onClick={() => {
      onPhoto(null);
      if (input.current) input.current.value = "";
    }}>×</button>}
    <input ref={input} type="file" accept="image/*" hidden onChange={(event) => {
      const file = event.target.files?.[0];
      if (file) onPhoto(file);
    }} />
  </div>;
}

function PhotoIcon() {
  return <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path d="M8 6 9.5 4h5L16 6h3a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h3Z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
    <circle cx="12" cy="13" r="3.5" stroke="currentColor" strokeWidth="1.5" />
  </svg>;
}
