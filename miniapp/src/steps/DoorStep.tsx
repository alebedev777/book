import type { Door } from "../api";
import { doorFace } from "../catalog";
import { ThemeGlyph } from "../ThemeGlyph";

export function DoorStep({
  doors,
  doorId,
  onChoose,
}: {
  doors: Door[];
  doorId: string | null;
  onChoose: (id: string) => void;
}) {
  return (
    <div className="doors">
      {doors.map((item) => {
        const selected = doorId === item.id;
        return (
          <button
            type="button"
            key={item.id}
            className={`door-card ${selected ? "on" : ""}`}
            onClick={() => onChoose(item.id)}
          >
            <span className="theme-mark" style={{ background: doorFace(item.id).tint }}>
              <ThemeGlyph id={item.id} />
            </span>
            <span className="theme-text">
              <strong>{item.title_ru}</strong>
              <em>{item.line}</em>
            </span>
          </button>
        );
      })}
    </div>
  );
}
