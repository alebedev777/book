import { useCallback, useEffect, useMemo, useState } from "react";
import {
  createOrder,
  fetchDoors,
  fetchStyles,
  getOrder,
  type Door,
  type Order,
  type Style,
} from "./api";
import { doorFace, FALLBACK_STYLES, LOCAL_DOORS } from "./catalog";
import { ConsentCheckbox } from "./legal/consent";
import { stylePreview } from "./previews";
import { StyleGallery } from "./StyleGallery";
import { getInitData, ready } from "./telegram";
import { ThemeGlyph } from "./ThemeGlyph";

type Step = "door" | "class" | "detail" | "style" | "child" | "photo" | "confirm" | "wait";
type Register = "life" | "wonder";
type Scene = "literal" | "image";

const FLOW: Step[] = ["door", "class", "detail", "style", "child", "photo", "confirm"];
const AGES = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"];
const SCENES: { id: Scene; title: string }[] = [
  { id: "literal", title: "Как в жизни ребёнка" },
  { id: "image", title: "Через зверя или предмет" },
];

const STEP_COPY: Record<Exclude<Step, "wait">, { kicker: string; title: string; lede: string }> = {
  door: {
    kicker: "Шаг 1 из 7",
    title: "О чём поговорим?",
    lede: "Выберите, что сейчас важно дома. Книга возьмёт одну историю.",
  },
  class: {
    kicker: "Шаг 2 из 7",
    title: "Что именно?",
    lede: "Одна ситуация. Сверху неё книга не добавит другую беду.",
  },
  detail: {
    kicker: "Шаг 3 из 7",
    title: "Как расскажем?",
    lede: "Можно ничего не писать. Если напишете, сказка пойдёт от ваших слов.",
  },
  style: {
    kicker: "Шаг 4 из 7",
    title: "В каком мире?",
    lede: "Листайте. В центре каждого мира стоит ребёнок — в книге на его месте будет ваш.",
  },
  child: {
    kicker: "Шаг 5 из 7",
    title: "Кто герой?",
    lede: "Имя прозвучит в сказке. Возраст помогает подобрать слова.",
  },
  photo: {
    kicker: "Шаг 6 из 7",
    title: "Поставьте ребёнка в кадр",
    lede: "Мир уже выбран. Фото нужно, чтобы герой был похож.",
  },
  confirm: {
    kicker: "Шаг 7 из 7",
    title: "Вот книга",
    lede: "Проверьте, о чём она. Если что-то не то — вернитесь на шаг назад.",
  },
};

async function compressImage(file: File, maxSide = 1280): Promise<Blob> {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
  const w = Math.round(bitmap.width * scale);
  const h = Math.round(bitmap.height * scale);
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  if (!ctx) return file;
  ctx.drawImage(bitmap, 0, 0, w, h);
  return new Promise((resolve, reject) => {
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("blob"))), "image/jpeg", 0.85);
  });
}

function explain(error: unknown): string {
  if (error instanceof Error) {
    if (error.message === "Failed to fetch" || error.message.includes("NetworkError")) {
      return "Не получилось связаться с сервером. Запустите API и попробуйте ещё раз.";
    }
    return error.message;
  }
  return "Ошибка заказа";
}

export function App() {
  const [step, setStep] = useState<Step>("door");
  const [doors, setDoors] = useState<Door[]>(LOCAL_DOORS);
  const [styles, setStyles] = useState<Style[]>(FALLBACK_STYLES);
  const [doorId, setDoorId] = useState<string | null>(null);
  const [classId, setClassId] = useState<string | null>(null);
  const [whoId, setWhoId] = useState<string | null>(null);
  const [whoCustom, setWhoCustom] = useState("");
  const [sceneId, setSceneId] = useState<Scene | null>(null);
  const [sceneCustom, setSceneCustom] = useState("");
  const [problem, setProblem] = useState("");
  const [register, setRegister] = useState<Register>("life");
  const [styleId, setStyleId] = useState<string | null>(FALLBACK_STYLES[0]?.id ?? null);
  const [childName, setChildName] = useState("");
  const [childAge, setChildAge] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [consent, setConsent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [offlineCatalog, setOfflineCatalog] = useState(false);
  const [order, setOrder] = useState<Order | null>(null);

  const initData = useMemo(() => getInitData(), []);

  useEffect(() => {
    ready();
    Promise.all([fetchDoors(), fetchStyles()])
      .then(([nextDoors, nextStyles]) => {
        if (nextDoors.length) setDoors(nextDoors);
        if (nextStyles.length) setStyles(nextStyles);
        setOfflineCatalog(false);
      })
      .catch(() => setOfflineCatalog(true));
  }, []);

  useEffect(() => {
    if (!photo) {
      setPhotoUrl(null);
      return;
    }
    const url = URL.createObjectURL(photo);
    setPhotoUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  const pollOrder = useCallback(
    (id: string) => {
      const timer = setInterval(async () => {
        try {
          const next = await getOrder(id, initData);
          setOrder(next);
          if (next.status === "done" || next.status === "failed") clearInterval(timer);
        } catch {
          /* retry */
        }
      }, 2500);
      return () => clearInterval(timer);
    },
    [initData]
  );

  useEffect(() => {
    if (!order?.id || order.status === "done" || order.status === "failed") return;
    return pollOrder(order.id);
  }, [order?.id, order?.status, pollOrder]);

  const door = doors.find((item) => item.id === doorId) ?? null;
  const storyClass = door?.classes.find((item) => item.id === classId) ?? null;
  const classTitle = storyClass?.title_ru ?? "";
  const whoOwn = whoCustom.trim();
  const sceneOwn = sceneCustom.trim();
  const whoTitle = whoOwn || storyClass?.who.find((item) => item.id === whoId)?.title_ru;
  const sceneTitle = sceneOwn || SCENES.find((item) => item.id === sceneId)?.title;
  const styleTitle = styles.find((style) => style.id === styleId)?.title_ru;
  const preview = styleId ? stylePreview(styleId) : undefined;

  const canDoorNext = doorId !== null;
  const canClassNext =
    storyClass !== null &&
    (storyClass.who.length === 0 || whoId !== null || whoOwn.length >= 2) &&
    (!storyClass.ask_scene || sceneId !== null || sceneOwn.length >= 2);
  const canStyleNext = styleId !== null;
  const registerLabel = register === "wonder" ? "Волшебство" : "Как в жизни";
  const canChildNext = childName.trim().length >= 2;
  const canPhotoNext = photo !== null && consent;
  const canAdvance =
    (step === "door" && canDoorNext) ||
    (step === "class" && canClassNext) ||
    step === "detail" ||
    (step === "style" && canStyleNext) ||
    (step === "child" && canChildNext) ||
    (step === "photo" && canPhotoNext) ||
    step === "confirm";

  function chooseDoor(id: string) {
    setDoorId(id);
    setClassId(null);
    setWhoId(null);
    setWhoCustom("");
    setSceneId(null);
    setSceneCustom("");
  }

  function chooseClass(id: string) {
    setClassId(id);
    setWhoId(null);
    setWhoCustom("");
    setSceneId(null);
    setSceneCustom("");
  }

  function choosePhoto(file: File | null) {
    setPhoto(file);
  }

  function goBack() {
    const index = FLOW.indexOf(step);
    if (index > 0) setStep(FLOW[index - 1]);
    setError(null);
  }

  async function submit() {
    if (!styleId || !photo || !consent) return;
    if (!initData) {
      setError("Откройте приложение из Telegram или задайте VITE_DEV_INIT_DATA для разработки.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const compressed = await compressImage(photo);
      const form = new FormData();
      form.append("init_data", initData);
      form.append("style_id", styleId);
      form.append("child_name", childName.trim());
      if (childAge) form.append("child_age", childAge);
      if (doorId) form.append("door_id", doorId);
      if (classId) form.append("theme_id", classId);
      if (whoOwn || whoId) form.append("story_who", whoOwn || whoId || "");
      if (sceneOwn || sceneId) form.append("story_scene", sceneOwn || sceneId || "");
      if (problem.trim()) form.append("story_problem", problem.trim());
      form.append("story_register", register);
      form.append("consent", consent ? "true" : "false");
      form.append("photo", compressed, "photo.jpg");

      const created = await createOrder(form);
      setStep("wait");
      setOrder({
        id: created.id,
        status: created.status,
        progress_percent: 0,
      });
    } catch (e) {
      setError(explain(e));
    } finally {
      setLoading(false);
    }
  }

  function goNext() {
    if (step === "confirm") {
      void submit();
      return;
    }
    const index = FLOW.indexOf(step);
    if (index >= 0 && canAdvance) setStep(FLOW[index + 1]);
  }

  const copy =
    step === "wait"
      ? null
      : {
          ...STEP_COPY[step],
          lede:
            step === "detail" && storyClass?.fact_stands
              ? "Можно ничего не писать. Волшебство в этой истории не отменяет то, что случилось."
              : STEP_COPY[step].lede,
        };

  return (
    <div className="app">
      <header className="top">
        <p className="brand">Книжка</p>
        {copy && (
          <>
            <p className="step-label">{copy.kicker}</p>
            <h1>{copy.title}</h1>
            <p className="lede">{copy.lede}</p>
            <div className="meter" aria-hidden="true">
              {FLOW.map((id) => (
                <span
                  key={id}
                  className={
                    FLOW.indexOf(id) < FLOW.indexOf(step)
                      ? "done"
                      : id === step
                        ? "now"
                        : ""
                  }
                />
              ))}
            </div>
          </>
        )}
        {step === "wait" && (
          <>
            <p className="step-label">Создание</p>
            <h1>{order?.status === "done" ? "Книга готова" : "Книга собирается"}</h1>
            <p className="lede">
              {order?.status === "done"
                ? "Страницы можно посмотреть здесь, PDF также придёт в чат с ботом."
                : "Можно закрыть приложение — готовый PDF придёт в чат с ботом."}
            </p>
          </>
        )}
      </header>

      <main className="stage" key={step}>
        {step === "door" && (
          <div className="doors">
            {doors.map((item) => {
              const selected = doorId === item.id;
              return (
                <button
                  type="button"
                  key={item.id}
                  className={`door-card ${selected ? "on" : ""}`}
                  onClick={() => chooseDoor(item.id)}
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
        )}

        {step === "class" && door && (
          <div className="classes">
            {door.classes.map((item) => {
              const selected = classId === item.id;
              const mark = weightMark(item.weight);
              return (
                <div className="class-slot" key={item.id}>
                  <button
                    type="button"
                    className={`class-card ${selected ? "on" : ""}`}
                    onClick={() => chooseClass(item.id)}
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
                                    onClick={() => {
                                      setWhoId(option.id);
                                      setWhoCustom("");
                                    }}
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
                                  onChange={(event) => {
                                    setWhoCustom(event.target.value);
                                    if (event.target.value.trim()) setWhoId(null);
                                  }}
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
                                    onClick={() => {
                                      setSceneId(option.id);
                                      setSceneCustom("");
                                    }}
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
                                  onChange={(event) => {
                                    setSceneCustom(event.target.value);
                                    if (event.target.value.trim()) setSceneId(null);
                                  }}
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
        )}

        {step === "detail" && (
          <div className="detail">
            <label className="field-label" htmlFor="story-problem">
              История <span>можно пропустить</span>
            </label>
            <textarea
              id="story-problem"
              value={problem}
              placeholder={storyClass?.hint || "Что происходит у вас"}
              onChange={(e) => setProblem(e.target.value)}
              rows={5}
              maxLength={2000}
            />
            <p className="field-label">Как устроен мир</p>
            <div className="register">
              <button
                type="button"
                className={register === "life" ? "on" : ""}
                onClick={() => setRegister("life")}
              >
                Как в жизни
              </button>
              <button
                type="button"
                className={register === "wonder" ? "on" : ""}
                onClick={() => setRegister("wonder")}
              >
                Волшебство
              </button>
            </div>
          </div>
        )}

        {step === "style" && (
          <StyleGallery styles={styles} styleId={styleId} onSelect={setStyleId} />
        )}

        {step === "child" && (
          <div className="child">
            <label className="name-label" htmlFor="child-name">
              Имя
            </label>
            <input
              id="child-name"
              className="name-input"
              value={childName}
              placeholder="Имя"
              onChange={(e) => setChildName(e.target.value)}
              maxLength={80}
              autoComplete="off"
            />
            <p className="field-label">
              Сколько лет <span>можно пропустить</span>
            </p>
            <div className="ages">
              {AGES.map((age) => (
                <button
                  type="button"
                  key={age}
                  className={`age ${childAge === age ? "on" : ""}`}
                  onClick={() => setChildAge((current) => (current === age ? "" : age))}
                >
                  {age}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "photo" && (
          <div className="photo-step">
            <div className="photo-stage">
              {preview ? (
                <img className="photo-world" src={preview} alt="" />
              ) : (
                <div className="art-fallback" />
              )}
              {photoUrl && (
                <div className="photo-hero">
                  <img src={photoUrl} alt="Фото ребёнка" />
                </div>
              )}
              <div className="photo-bar">
                <label className="photo-btn">
                  {photoUrl ? "Заменить фото" : "Добавить фото"}
                  <input
                    type="file"
                    accept="image/*"
                    onChange={(e) => choosePhoto(e.target.files?.[0] ?? null)}
                  />
                </label>
                <p>Лицо крупно, при дневном свете, без фильтров</p>
              </div>
            </div>
            <ConsentCheckbox checked={consent} onChange={setConsent} />
          </div>
        )}

        {step === "confirm" && (
          <div className="confirm">
            <BookCover image={preview} title={classTitle} photo={photoUrl} />
            <ul className="facts">
              <li>
                <span>Имя</span>
                <strong>
                  {childName.trim()}
                  {childAge ? `, ${childAge}` : ""}
                </strong>
              </li>
              <li>
                <span>Дверь</span>
                <strong>{door?.title_ru}</strong>
              </li>
              <li>
                <span>Ситуация</span>
                <strong>{classTitle}</strong>
              </li>
              {whoTitle && (
                <li>
                  <span>О ком</span>
                  <strong>{whoTitle}</strong>
                </li>
              )}
              {sceneTitle && (
                <li>
                  <span>Сцена</span>
                  <strong>{sceneTitle}</strong>
                </li>
              )}
              <li>
                <span>Стиль</span>
                <strong>{styleTitle}</strong>
              </li>
              <li>
                <span>Мир</span>
                <strong>{registerLabel}</strong>
              </li>
              {problem.trim() && (
                <li className="story">
                  <span>История</span>
                  <strong>{problem.trim()}</strong>
                </li>
              )}
            </ul>
            {offlineCatalog && (
              <p className="note">
                Каталог открыт локально. Чтобы отправить заказ, нужен запущенный сервер.
              </p>
            )}
          </div>
        )}

        {step === "wait" && order && (
          <div className="wait">
            <BookCover
              image={preview}
              title={classTitle}
              photo={photoUrl}
              working={order.status !== "done" && order.status !== "failed"}
            />
            <div className="progress" aria-hidden="true">
              <span style={{ width: `${order.progress_percent}%` }} />
            </div>
            <p className="wait-status">
              {order.progress_percent}% · {statusLabel(order.status)}
            </p>
            <ol className="phases">
              {PHASES.map((phase) => (
                <li key={phase.id} data-state={phaseState(order.status, phase.id)}>
                  <i />
                  {phase.label}
                </li>
              ))}
            </ol>
            {order.status === "done" && (
              <div className="preview">
                {order.preview_urls?.map((url) => (
                  <img key={url} src={url} alt="Превью страницы" />
                ))}
                {order.pdf_url && (
                  <a className="primary link" href={order.pdf_url} target="_blank" rel="noreferrer">
                    Скачать PDF
                  </a>
                )}
              </div>
            )}
            {order.status === "failed" && <p className="error">{order.error_message}</p>}
          </div>
        )}
      </main>

      {error && <p className="error banner">{error}</p>}

      {step !== "wait" && (
        <footer className="dock">
          {step !== "door" && (
            <button type="button" className="back" onClick={goBack}>
              Назад
            </button>
          )}
          <button type="button" className="primary" disabled={!canAdvance || loading} onClick={goNext}>
            {step === "confirm" ? (loading ? "Отправляем…" : "Создать книгу") : "Дальше"}
          </button>
        </footer>
      )}
    </div>
  );
}

function BookCover({
  image,
  title,
  photo,
  working = false,
}: {
  image?: string;
  title: string;
  photo: string | null;
  working?: boolean;
}) {
  return (
    <div className={`cover ${working ? "working" : ""}`}>
      <div className="cover-art">
        {image ? <img src={image} alt="" /> : <div className="art-fallback" />}
        <div className="cover-shade" />
        {photo && (
          <div className="cover-photo">
            <img src={photo} alt="" />
          </div>
        )}
        <div className="cover-copy">
          <strong>{title}</strong>
        </div>
      </div>
    </div>
  );
}

const PHASES = [
  { id: "text", label: "Пишем сказку" },
  { id: "images", label: "Рисуем иллюстрации" },
  { id: "pdf", label: "Собираем книгу" },
] as const;

function phaseState(status: Order["status"], id: (typeof PHASES)[number]["id"]): "done" | "now" | "todo" {
  const rank: Record<Order["status"], number> = {
    pending: 0,
    generating_text: 0,
    generating_images: 1,
    building_pdf: 2,
    done: 3,
    failed: -1,
  };
  const index = id === "text" ? 0 : id === "images" ? 1 : 2;
  const current = rank[status];
  if (current < 0) return "todo";
  if (current > index) return "done";
  if (current === index) return "now";
  return "todo";
}

function weightMark(weight: "ordinary" | "careful" | "adult"): string | null {
  if (weight === "careful") return "Бережно";
  if (weight === "adult") return "Прямо и тихо";
  return null;
}

function statusLabel(status: Order["status"]): string {
  const map: Record<Order["status"], string> = {
    pending: "В очереди",
    generating_text: "Пишем сказку",
    generating_images: "Рисуем иллюстрации",
    building_pdf: "Собираем PDF",
    done: "Готово",
    failed: "Ошибка",
  };
  return map[status];
}
