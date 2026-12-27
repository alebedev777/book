import type { Door } from "../api/api";
import { doorFace } from "../api/catalog";
import { ThemeGlyph } from "../ui/ThemeGlyph";
import { OWN_DOOR } from "../wizard/wizard";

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
      <button
        type="button"
        className={`door-card ${doorId === OWN_DOOR ? "on" : ""}`}
        onClick={() => onChoose(OWN_DOOR)}
      >
        <span className="theme-mark" style={{ background: doorFace(OWN_DOOR).tint }}>
          <ThemeGlyph id={OWN_DOOR} />
        </span>
        <span className="theme-text">
          <strong>Своя история</strong>
          <em>Любимая игра, семейный момент или ваша задумка</em>
        </span>
      </button>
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
