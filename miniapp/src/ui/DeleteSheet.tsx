import { useEffect, useState } from "react";
import type { Character } from "../api/api";

export function DeleteSheet({
  character,
  loading,
  onKeep,
  onDelete,
}: {
  character: Character | null;
  loading: boolean;
  onKeep: () => void;
  onDelete: (character: Character) => void;
}) {
  const name = character?.name;
  const [lastName, setLastName] = useState(name);
  // Keep the text in place while the sheet fades after a successful deletion.
  useEffect(() => {
    if (name !== undefined) setLastName(name);
  }, [name]);

  return (
    <div className="sheet-back" data-open={Boolean(character)} inert={!character}
      onClick={() => character && !loading && onKeep()}>
      <div
        className="sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-title"
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id="delete-title">Удалить профиль ребёнка?</h2>
        <p>Профиль «{name ?? lastName}» исчезнет из списка. Готовые книги останутся.</p>
        <div className="dock">
          <button type="button" className="back" onClick={onKeep} disabled={loading}>
            Оставить
          </button>
          <button type="button" className="primary danger" onClick={() => character && onDelete(character)} disabled={loading}>
            {loading ? "Удаляем…" : "Удалить"}
          </button>
        </div>
      </div>
    </div>
  );
}
