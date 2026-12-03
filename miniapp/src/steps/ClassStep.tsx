import type { Door } from "../api";
import { SCENES, weightMark, type Scene } from "../wizard";

export function ClassStep({
  door,
  classId,
  whoId,
  whoCustom,
  sceneId,
  sceneCustom,
  onChooseClass,
  onWho,
  onWhoCustom,
  onScene,
  onSceneCustom,
}: {
  door: Door;
  classId: string | null;
  whoId: string | null;
  whoCustom: string;
  sceneId: Scene | null;
  sceneCustom: string;
  onChooseClass: (id: string) => void;
  onWho: (id: string) => void;
  onWhoCustom: (value: string) => void;
  onScene: (id: Scene) => void;
  onSceneCustom: (value: string) => void;
}) {
  const whoOwn = whoCustom.trim();
  const sceneOwn = sceneCustom.trim();

  return (
    <div className="classes">
      {door.classes.map((item) => {
        const selected = classId === item.id;
        const mark = weightMark(item.weight);
        return (
          <div className="class-slot" key={item.id}>
            <button
              type="button"
              className={`class-card ${selected ? "on" : ""}`}
              onClick={() => onChooseClass(item.id)}
            >
              <span className="theme-text">
                <strong>{item.title_ru}</strong>
                <em>{item.line}</em>
              </span>
              {mark && <i className="mark">{mark}</i>}
            </button>
            {selected && (
              <div className="class-note">
                <div className="class-note-body">
                  <div className="class-note-card">
                    <p>{item.promise}</p>
                    {item.who.length > 0 && (
                      <>
                        <p className="field-label">О ком</p>
                        <div className="choice-row">
                          {item.who.map((option) => (
                            <button
                              type="button"
                              key={option.id}
                              className={whoId === option.id && !whoOwn ? "on" : ""}
                              onClick={() => onWho(option.id)}
                            >
                              {option.title_ru}
                            </button>
                          ))}
                        </div>
                        <label className={`own-line ${whoOwn ? "on" : ""}`}>
                          <span>Свой вариант</span>
                          <input
                            value={whoCustom}
                            placeholder="Например: крёстная, воспитатель"
                            maxLength={160}
                            onChange={(event) => onWhoCustom(event.target.value)}
                          />
                        </label>
                      </>
                    )}
                    {item.ask_scene && (
                      <>
                        <p className="field-label">Как показать</p>
                        <div className="choice-row">
                          {SCENES.map((option) => (
                            <button
                              type="button"
                              key={option.id}
                              className={sceneId === option.id && !sceneOwn ? "on" : ""}
                              onClick={() => onScene(option.id)}
                            >
                              {option.title}
                            </button>
                          ))}
                        </div>
                        <label className={`own-line ${sceneOwn ? "on" : ""}`}>
                          <span>Свой вариант</span>
                          <input
                            value={sceneCustom}
                            placeholder="Например: через бумажный кораблик"
                            maxLength={160}
                            onChange={(event) => onSceneCustom(event.target.value)}
                          />
                        </label>
                        <p className="quiet">Слово факта останется и в своём варианте.</p>
                      </>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
