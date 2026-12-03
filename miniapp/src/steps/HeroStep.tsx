import type { Character } from "../api";
import { ChildFields } from "../AgeField";

export function HeroStep({
  creating,
  hasSaved,
  editor,
  savedCharacters,
  characterId,
  pickedStyleId,
  childName,
  childAge,
  editName,
  editAge,
  editPhoto,
  editPhotoUrl,
  onChildName,
  onChildAge,
  onEditName,
  onEditAge,
  onEditPhoto,
  onChooseLook,
  onChooseDraft,
  onBeginEdit,
  onAskDelete,
  onStartCreate,
}: {
  creating: boolean;
  hasSaved: boolean;
  editor: Character | null;
  savedCharacters: Character[];
  characterId: string | null;
  pickedStyleId: string | null;
  childName: string;
  childAge: string;
  editName: string;
  editAge: string;
  editPhoto: File | null;
  editPhotoUrl: string | null;
  onChildName: (next: string) => void;
  onChildAge: (next: string) => void;
  onEditName: (next: string) => void;
  onEditAge: (next: string) => void;
  onEditPhoto: (file: File | null) => void;
  onChooseLook: (character: Character, style: string) => void;
  onChooseDraft: (character: Character) => void;
  onBeginEdit: (character: Character) => void;
  onAskDelete: (id: string) => void;
  onStartCreate: () => void;
}) {
  if (creating || !hasSaved) {
    return (
      <div className="child">
        <ChildFields
          nameId="child-name"
          ageId="child-age"
          name={childName}
          age={childAge}
          onName={onChildName}
          onAge={onChildAge}
        />
      </div>
    );
  }

  if (editor) {
    return (
      <div className="child">
        <ChildFields
          nameId="edit-name"
          ageId="edit-age"
          name={editName}
          age={editAge}
          onName={onEditName}
          onAge={onEditAge}
        />
        <div className="edit-photo">
          <img src={editPhotoUrl || editor.photo_url} alt="" />
          <label className="photo-btn">
            {editPhoto ? "Другое фото" : "Заменить фото"}
            <input
              type="file"
              accept="image/*"
              onChange={(event) => onEditPhoto(event.target.files?.[0] ?? null)}
            />
          </label>
        </div>
        <p className="quiet">Новое фото заменит портреты. Они появятся в следующей книге.</p>
      </div>
    );
  }

  return (
    <div className="looks">
      {savedCharacters.map((character) => {
        const ready = character.looks.filter((look) => look.status === "ready" && look.image_url);
        const pending = character.looks.filter((look) => look.status === "pending");
        return (
          <section className="hero-group" key={character.id}>
            {ready.map((look) => (
              <button
                type="button"
                key={`${character.id}-${look.style_id}`}
                className={`look-card ${characterId === character.id && pickedStyleId === look.style_id ? "on" : ""}`}
                onClick={() => onChooseLook(character, look.style_id)}
              >
                <img src={look.image_url || character.photo_url} alt="" />
                <span className="theme-text">
                  <strong>{character.name}</strong>
                  <em>{look.title_ru}</em>
                </span>
              </button>
            ))}
            {character.looks.length === 0 && (
              <button
                type="button"
                className={`look-card ${characterId === character.id && pickedStyleId === null ? "on" : ""}`}
                onClick={() => onChooseDraft(character)}
              >
                <img src={character.photo_url} alt="" />
                <span className="theme-text">
                  <strong>{character.name}</strong>
                  <em>Портреты появятся после первой книги</em>
                </span>
              </button>
            )}
            {pending.map((look) => (
              <div className="look-card wait" key={`${character.id}-${look.style_id}-pending`}>
                <img src={character.photo_url} alt="" />
                <span className="theme-text">
                  <strong>{character.name}</strong>
                  <em>{look.title_ru} · рисуем</em>
                </span>
              </div>
            ))}
            <div className="hero-actions">
              <button type="button" onClick={() => onBeginEdit(character)}>
                Изменить
              </button>
              <button type="button" className="remove" onClick={() => onAskDelete(character.id)}>
                Удалить
              </button>
            </div>
          </section>
        );
      })}
      <button type="button" className="ghost" onClick={onStartCreate}>
        Другой ребёнок
      </button>
    </div>
  );
}
