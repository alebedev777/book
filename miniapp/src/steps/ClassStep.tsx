import type { ReactNode } from "react";
import type { Door } from "../api/api";
import { OWN_DOOR, SCENES, type Scene } from "../wizard/wizard";

export function ClassStep({
  door,
  children,
  conflict,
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
  children?: ReactNode;
  conflict?: string;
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
      <div className="class-slot">
        <button type="button" className={`class-card ${classId === OWN_DOOR ? "on" : ""}`}
          aria-expanded={classId === OWN_DOOR} onClick={() => onChooseClass(OWN_DOOR)}>
          <span className="theme-text"><strong>Своя история</strong><em>Описать свою ситуацию или идею</em></span>
        </button>
        {classId === OWN_DOOR && children}
      </div>
      {door.classes.map((item) => {
        const selected = classId === item.id;
        return (
          <div className="class-slot" key={item.id}>
            <button
              type="button"
              aria-expanded={selected}
              className={`class-card ${selected ? "on" : ""}`}
              onClick={() => onChooseClass(item.id)}
            >
              <span className="theme-text">
                <strong>{item.title_ru}</strong>
                <em>{item.line}</em>
              </span>
            </button>
            {selected && (item.detail_optional || item.who.length > 0 || item.ask_scene) && (
              <div className="class-note">
                <div className="class-note-body">
                  <div className="class-note-card">
                    {conflict && <p role="alert">Раньше вы попросили не включать в книги тему «{conflict}». Пожалуйста, выберите другую историю.</p>}
                    {item.focus_options?.length ? <>
                      <p className="field-label">Чему уделим больше места?</p>
                      <div className="choice-row">{item.focus_options.map((option) =>
                        <button key={option} type="button" aria-pressed={sceneOwn === option}
                          className={sceneOwn === option ? "on" : ""} onClick={() => onSceneCustom(sceneOwn === option ? "" : option)}>
                          {option}
                        </button>)}</div>
                    </> : null}
                    {item.who.length > 0 && (
                      <>
                        <p className="field-label">О ком расскажем?</p>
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
                            placeholder="Например, тётя или близкий друг"
                            maxLength={160}
                            onChange={(event) => onWhoCustom(event.target.value)}
                          />
                        </label>
                      </>
                    )}
                    {item.ask_scene && (
                      <>
                        <p className="field-label">Как показать ситуацию?</p>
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
                      </>
                    )}
                    {children}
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
