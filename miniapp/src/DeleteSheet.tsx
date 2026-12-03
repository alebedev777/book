import type { Character } from "./api";

export function DeleteSheet({
  character,
  loading,
  onKeep,
  onDelete,
}: {
  character: Character;
  loading: boolean;
  onKeep: () => void;
  onDelete: () => void;
}) {
  return (
    <div className="sheet-back" onClick={() => !loading && onKeep()}>
      <div
        className="sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-title"
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id="delete-title">Удалить {character.name}?</h2>
        <p>Ребёнок исчезнет из списка. Уже собранные книги останутся.</p>
        <div className="dock">
          <button type="button" className="back" onClick={onKeep} disabled={loading}>
            Оставить
          </button>
          <button type="button" className="primary danger" onClick={onDelete} disabled={loading}>
            {loading ? "Удаляем…" : "Удалить"}
          </button>
        </div>
      </div>
    </div>
  );
}
