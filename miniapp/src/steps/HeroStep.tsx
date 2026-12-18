import type { Character } from "../api";
import { HeroChildForm } from "../AgeField";
import { latestReadyLook } from "../wizard";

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
  onEditContext,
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
  onEditContext: (character: Character, step: "child_profile" | "near_people") => void;
}) {
  if (creating || !hasSaved) {
    return (
      <HeroChildForm
        nameId="child-name"
        ageId="child-age"
        name={childName}
        age={childAge}
        onName={onChildName}
        onAge={onChildAge}
      />
    );
  }

  if (editor) {
    return (
      <div className="hero-edit">
        <HeroChildForm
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
        <p className="quiet">Для следующих книг мы нарисуем героя по новому фото.</p>
      </div>
    );
  }

  return (
    <div className="looks">
      {savedCharacters.map((character) => {
        const look = latestReadyLook(character);
        const selected = characterId === character.id && pickedStyleId === (look?.style_id ?? null);
        return (
          <section className={`hero-group${selected ? " on" : ""}`} key={character.id}>
            {look ? (
              <button
                type="button"
                className="look-card"
                aria-pressed={selected}
                onClick={() => onChooseLook(character, look.style_id)}
              >
                <img src={look.image_url || character.photo_url} alt="" />
                <span className="theme-text">
                  <strong>{character.name}</strong>
                  <em>{look.title_ru}</em>
                </span>
              </button>
            ) : (
              <button
                type="button"
                className="look-card"
                aria-pressed={selected}
                onClick={() => onChooseDraft(character)}
              >
                <img src={character.photo_url} alt="" />
                <span className="theme-text">
                  <strong>{character.name}</strong>
                </span>
              </button>
            )}
            <div className="hero-actions" role="group" aria-label={`Действия: ${character.name}`}>
              <button type="button" className="hero-action-link" onClick={() => onEditContext(character, "child_profile")}>О ребёнке</button>
              <button type="button" className="hero-action-link" onClick={() => onEditContext(character, "near_people")}>Близкие</button>
              <button type="button" className="hero-action-icon" aria-label={`Изменить: ${character.name}`} title="Изменить имя и фото" onClick={() => onBeginEdit(character)}>
                <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <path d="m14.5 5.5 4 4M4 20l4.5-1 11-11a2.8 2.8 0 0 0-4-4l-11 11L4 20Z" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </button>
              <button type="button" className="hero-action-icon remove" aria-label={`Удалить: ${character.name}`} title="Удалить ребёнка" onClick={() => onAskDelete(character.id)}>
                <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5m4-5v5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </button>
            </div>
          </section>
        );
      })}
      <button type="button" className="ghost" onClick={onStartCreate}>
        Добавить ребёнка
      </button>
    </div>
  );
}
