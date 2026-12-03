import { useCallback, useEffect, useMemo, useState } from "react";
import {
  createCharacter,
  createOrder,
  deleteCharacter,
  fetchDoors,
  fetchMe,
  fetchStyles,
  getOrder,
  updateCharacter,
  type Character,
  type Door,
  type Me,
  type Order,
  type Style,
} from "./api";
import { doorFace, FALLBACK_STYLES, LOCAL_DOORS } from "./catalog";
import { ConsentCheckbox } from "./legal/consent";
import { stylePreview } from "./previews";
import { StoryVoice } from "./StoryVoice";
import { StyleGallery } from "./StyleGallery";
import { getInitData, getTelegramUser, ready } from "./telegram";
import { ThemeGlyph } from "./ThemeGlyph";
import plate from "../data/view.png";

type Step = "hero" | "photo" | "door" | "class" | "detail" | "style" | "confirm" | "wait";
type Register = "life" | "wonder";
type Scene = "literal" | "image";

function bookFlow(reusesLook: boolean, needsPhoto: boolean): Step[] {
  const themes: Step[] = reusesLook
    ? ["door", "class", "detail", "confirm"]
    : ["door", "class", "detail", "style", "confirm"];
  return needsPhoto ? ["hero", "photo", ...themes] : ["hero", ...themes];
}
const AGES = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"];
const SCENES: { id: Scene; title: string }[] = [
  { id: "literal", title: "Как в жизни ребёнка" },
  { id: "image", title: "Через зверя или предмет" },
];

const STEP_COPY: Record<Exclude<Step, "wait">, { title: string; lede: string }> = {
  hero: {
    title: "Кто герой?",
    lede: "Имя прозвучит в сказке.",
  },
  photo: {
    title: "Фото ребёнка",
    lede: "Так герой будет похож.",
  },
  door: {
    title: "О чём поговорим?",
    lede: "Выберите, что сейчас важно дома. Книга возьмёт одну историю.",
  },
  class: {
    title: "Что именно?",
    lede: "Одна ситуация. Сверху неё книга не добавит другую беду.",
  },
  detail: {
    title: "Как расскажем?",
    lede: "Можно ничего не писать. Если напишете, сказка пойдёт от ваших слов.",
  },
  style: {
    title: "В каком мире?",
    lede: "Листайте. В центре каждого мира стоит ребёнок — в книге на его месте будет ваш.",
  },
  confirm: {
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

/** Обложка: look выбранного стиля → любой готовый портрет ребёнка → живое фото → upload в S3. */
function coverPortraitUrl(
  character: Character | null,
  styleId: string | null,
  photoUrl: string | null,
  creating: boolean,
): string | null {
  if (creating && photoUrl) return photoUrl;
  if (!character) return photoUrl;

  const ready = character.looks.filter((look) => look.status === "ready" && look.image_url);
  if (styleId) {
    const forStyle = ready.find((look) => look.style_id === styleId);
    if (forStyle?.image_url) return forStyle.image_url;
  }
  const fromPastBook = ready.at(-1)?.image_url ?? null;
  if (fromPastBook) return fromPastBook;

  return photoUrl ?? character.photo_url ?? null;
}

export function App() {
  const [step, setStep] = useState<Step>("hero");
  const [me, setMe] = useState<Me | null>(null);
  const [creating, setCreating] = useState(false);
  const [characterId, setCharacterId] = useState<string | null>(null);
  const [pickedStyleId, setPickedStyleId] = useState<string | null>(null);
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
  const [profileReady, setProfileReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [offlineCatalog, setOfflineCatalog] = useState(false);
  const [order, setOrder] = useState<Order | null>(null);
  const [editor, setEditor] = useState<Character | null>(null);
  const [editName, setEditName] = useState("");
  const [editAge, setEditAge] = useState("");
  const [editPhoto, setEditPhoto] = useState<File | null>(null);
  const [editPhotoUrl, setEditPhotoUrl] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<string | null>(null);

  const initData = useMemo(() => getInitData(), []);
  const telegramUser = useMemo(() => getTelegramUser(), []);

  useEffect(() => {
    ready();
    const started = performance.now();
    let cancelled = false;
    let timer = 0;
    const reveal = () => {
      const wait = Math.max(0, 2200 - (performance.now() - started));
      timer = window.setTimeout(() => {
        if (!cancelled) setProfileReady(true);
      }, wait);
    };

    Promise.all([fetchDoors(), fetchStyles()])
      .then(([nextDoors, nextStyles]) => {
        if (cancelled) return;
        if (nextDoors.length) setDoors(nextDoors);
        if (nextStyles.length) setStyles(nextStyles);
        setOfflineCatalog(false);
      })
      .catch(() => {
        if (!cancelled) setOfflineCatalog(true);
      });

    if (!initData) {
      setCreating(true);
      reveal();
      return () => {
        cancelled = true;
        window.clearTimeout(timer);
      };
    }

    const profileTask = Promise.race([
      fetchMe(initData),
      new Promise<never>((_, reject) => {
        window.setTimeout(() => reject(new Error("timeout")), 2500);
      }),
    ]);
    profileTask
      .then((profile) => {
        if (!cancelled) setMe(profile);
      })
      .catch(() => {
        if (cancelled) return;
        setOfflineCatalog(true);
        setCreating(true);
      })
      .finally(() => {
        if (!cancelled) reveal();
      });

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [initData]);

  useEffect(() => {
    if (!photo) {
      setPhotoUrl(null);
      return;
    }
    const url = URL.createObjectURL(photo);
    setPhotoUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  useEffect(() => {
    if (!editPhoto) {
      setEditPhotoUrl(null);
      return;
    }
    const url = URL.createObjectURL(editPhoto);
    setEditPhotoUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [editPhoto]);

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

  useEffect(() => {
    if (!me || characterId || creating) return;
    for (const character of me.characters) {
      const look = character.looks.find((item) => item.status === "ready" && item.image_url);
      if (!look) continue;
      setCharacterId(character.id);
      setPickedStyleId(look.style_id);
      setStyleId(look.style_id);
      setChildName(character.name);
      setChildAge(character.age ? String(character.age) : "");
      return;
    }
  const draft = me.characters.find((character) => character.looks.length === 0);
  if (draft) {
    setCharacterId(draft.id);
    setPickedStyleId(null);
    setChildName(draft.name);
    setChildAge(draft.age ? String(draft.age) : "");
    return;
  }
  if (me.characters.length === 0) setCreating(true);
  }, [me, characterId, creating]);

  const looksPending = me?.characters.some((character) =>
    character.looks.some((look) => look.status === "pending")
  );

  useEffect(() => {
    if (!initData || !looksPending) return;
    const timer = setInterval(() => {
      fetchMe(initData)
        .then(setMe)
        .catch(() => undefined);
    }, 3000);
    return () => clearInterval(timer);
  }, [initData, looksPending]);

  useEffect(() => {
    if (order?.status !== "done" || !initData) return;
    fetchMe(initData)
      .then(setMe)
      .catch(() => undefined);
  }, [order?.status, initData]);

  const door = doors.find((item) => item.id === doorId) ?? null;
  const storyClass = door?.classes.find((item) => item.id === classId) ?? null;
  const classTitle = storyClass?.title_ru ?? "";
  const whoOwn = whoCustom.trim();
  const sceneOwn = sceneCustom.trim();
  const whoTitle = whoOwn || storyClass?.who.find((item) => item.id === whoId)?.title_ru;
  const sceneTitle = sceneOwn || SCENES.find((item) => item.id === sceneId)?.title;
  const styleTitle = styles.find((style) => style.id === styleId)?.title_ru;
  const preview = styleId ? stylePreview(styleId) : undefined;
  const savedCharacters = me?.characters ?? [];
  const deleting = savedCharacters.find((item) => item.id === pendingDelete) ?? null;
  const hasSaved = savedCharacters.length > 0;
  const showCreateForm = creating || !hasSaved;
  const reusesLook = !creating && pickedStyleId !== null;
  const needsPhoto = showCreateForm;
  const FLOW = bookFlow(reusesLook, needsPhoto);
  const selectedCharacter = savedCharacters.find((item) => item.id === characterId) ?? null;
  const portraitUrl = coverPortraitUrl(selectedCharacter, styleId, photoUrl, creating);

  const canDoorNext = doorId !== null;
  const canClassNext =
    storyClass !== null &&
    (storyClass.who.length === 0 || whoId !== null || whoOwn.length >= 2) &&
    (!storyClass.ask_scene || sceneId !== null || sceneOwn.length >= 2);
  const canStyleNext = styleId !== null;
  const registerLabel = register === "wonder" ? "Волшебство" : "Как в жизни";
  const canHeroNext = showCreateForm ? childName.trim().length >= 2 : characterId !== null;
  const canPhotoNext = photo !== null && consent;
  const creditsLeft = (me?.books_balance ?? 1) > 0;
  const canAdvance =
    (step === "hero" && canHeroNext) ||
    (step === "photo" && canPhotoNext) ||
    (step === "door" && canDoorNext) ||
    (step === "class" && canClassNext) ||
    step === "detail" ||
    (step === "style" && canStyleNext) ||
    (step === "confirm" && creditsLeft);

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

  function chooseLook(character: Character, style: string) {
    setCreating(false);
    setCharacterId(character.id);
    setPickedStyleId(style);
    setStyleId(style);
    setChildName(character.name);
    setChildAge(character.age ? String(character.age) : "");
    setPhoto(null);
  }

  function chooseDraft(character: Character) {
    setCreating(false);
    setCharacterId(character.id);
    setPickedStyleId(null);
    setChildName(character.name);
    setChildAge(character.age ? String(character.age) : "");
    setPhoto(null);
  }

  function startCreate() {
    setEditor(null);
    setPendingDelete(null);
    setCreating(true);
    setPickedStyleId(null);
    setChildName("");
    setChildAge("");
    setPhoto(null);
    setConsent(false);
  }

  function beginEdit(character: Character) {
    setPendingDelete(null);
    setEditor(character);
    setEditName(character.name);
    setEditAge(character.age ? String(character.age) : "");
    setEditPhoto(null);
    setError(null);
  }

  function closeEditor() {
    setEditor(null);
    setEditPhoto(null);
  }

  async function saveEdit() {
    if (!editor || editName.trim().length < 2) return;
    if (!initData) {
      setError("Откройте приложение из Telegram или задайте VITE_DEV_INIT_DATA для разработки.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("init_data", initData);
      form.append("child_name", editName.trim());
      form.append("child_age", editAge);
      if (editPhoto) {
        const compressed = await compressImage(editPhoto);
        form.append("photo", compressed, "photo.jpg");
      }
      const updated = await updateCharacter(editor.id, form);
      setMe((current) =>
        current
          ? { ...current, characters: current.characters.map((item) => (item.id === updated.id ? updated : item)) }
          : current
      );
      if (characterId === updated.id) {
        const ready = updated.looks.find((look) => look.status === "ready" && look.image_url);
        if (ready && !editPhoto) chooseLook(updated, ready.style_id);
        else chooseDraft(updated);
      }
      closeEditor();
    } catch (e) {
      setError(explain(e));
    } finally {
      setLoading(false);
    }
  }

  async function removeHero(character: Character) {
    if (!initData) {
      setError("Откройте приложение из Telegram или задайте VITE_DEV_INIT_DATA для разработки.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await deleteCharacter(character.id, initData);
      setMe((current) =>
        current ? { ...current, characters: current.characters.filter((item) => item.id !== character.id) } : current
      );
      if (characterId === character.id) {
        setCharacterId(null);
        setPickedStyleId(null);
        setChildName("");
        setChildAge("");
      }
      setPendingDelete(null);
    } catch (e) {
      setError(explain(e));
    } finally {
      setLoading(false);
    }
  }

  function goBack() {
    if (editor) {
      closeEditor();
      return;
    }
    if (step === "hero" && creating && hasSaved) {
      setCreating(false);
      setCharacterId(null);
      setPickedStyleId(null);
      setChildName("");
      setChildAge("");
      setPhoto(null);
      setConsent(false);
      setError(null);
      return;
    }
    const index = FLOW.indexOf(step);
    if (index > 0) setStep(FLOW[index - 1]);
    setError(null);
  }

  async function submitOrder() {
    if (!styleId || !characterId) return;
    if (!initData) {
      setError("Откройте приложение из Telegram или задайте VITE_DEV_INIT_DATA для разработки.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("init_data", initData);
      form.append("character_id", characterId);
      form.append("style_id", styleId);
      if (doorId) form.append("door_id", doorId);
      if (classId) form.append("theme_id", classId);
      if (whoOwn || whoId) form.append("story_who", whoOwn || whoId || "");
      if (sceneOwn || sceneId) form.append("story_scene", sceneOwn || sceneId || "");
      if (problem.trim()) form.append("story_problem", problem.trim());
      form.append("story_register", register);

      const created = await createOrder(form);
      setMe((current) =>
        current
          ? { ...current, books_balance: Math.max(0, current.books_balance - 1) }
          : current,
      );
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

  async function saveHero() {
    if (!initData) {
      setError("Откройте приложение из Telegram или задайте VITE_DEV_INIT_DATA для разработки.");
      return;
    }
    if (!photo || !consent || childName.trim().length < 2) return;
    setLoading(true);
    setError(null);
    try {
      const compressed = await compressImage(photo);
      const form = new FormData();
      form.append("init_data", initData);
      form.append("child_name", childName.trim());
      if (childAge) form.append("child_age", childAge);
      form.append("consent", "true");
      form.append("photo", compressed, "photo.jpg");
      const created = await createCharacter(form);
      setMe((current) => {
        const characters = [...(current?.characters ?? []).filter((item) => item.id !== created.id), created];
        return {
          user: current?.user ?? {
            telegram_user_id: telegramUser?.id ?? 0,
            first_name: telegramUser?.first_name ?? "",
            last_name: telegramUser?.last_name,
            username: telegramUser?.username,
            photo_url: telegramUser?.photo_url,
          },
          characters,
          books_balance: current?.books_balance ?? 0,
          books_purchased: current?.books_purchased ?? 0,
          amount_paid_minor: current?.amount_paid_minor ?? 0,
          referral_code: current?.referral_code ?? "",
          referral_link: current?.referral_link,
        };
      });
      chooseDraft(created);
      setConsent(false);
      setStep("door");
    } catch (e) {
      setError(explain(e));
    } finally {
      setLoading(false);
    }
  }

  function goNext() {
    if (step === "confirm") {
      void submitOrder();
      return;
    }
    if (step === "photo") {
      void saveHero();
      return;
    }
    const index = FLOW.indexOf(step);
    if (index >= 0 && canAdvance) setStep(FLOW[index + 1]);
  }

  function startAnother() {
    setOrder(null);
    setDoorId(null);
    setClassId(null);
    setWhoId(null);
    setWhoCustom("");
    setSceneId(null);
    setSceneCustom("");
    setProblem("");
    setRegister("life");
    setCharacterId(null);
    setPickedStyleId(null);
    setCreating(false);
    setPhoto(null);
    setConsent(false);
    setStep("hero");
    setError(null);
    if (initData) {
      fetchMe(initData)
        .then(setMe)
        .catch(() => undefined);
    }
  }

  const picking = step === "hero" && !creating && hasSaved;
  const copy =
    step === "wait"
      ? null
      : {
          title: picking ? "Кто в книге?" : STEP_COPY[step].title,
          lede:
            step === "detail" && storyClass?.fact_stands
              ? "Можно ничего не писать. Волшебство в этой истории не отменяет то, что случилось."
              : picking
                ? "Выберите готового героя или добавьте другого ребёнка."
                : STEP_COPY[step].lede,
          kicker: `Шаг ${FLOW.indexOf(step) + 1} из ${FLOW.length}`,
        };
  const clientName = me?.user.first_name || telegramUser?.first_name || "Вы";
  const clientPhoto = me?.user.photo_url || telegramUser?.photo_url || null;
  const opening = !profileReady;

  if (opening) {
    return (
      <div className="app arrival-app">
        <Arrival />
      </div>
    );
  }

  return (
    <div className="app">
      <header className="top">
        <div className="client-row">
          <div className="client">
            {clientPhoto ? (
              <img src={clientPhoto} alt="" />
            ) : (
              <span className="avatar">{clientName.slice(0, 1).toUpperCase()}</span>
            )}
            <strong>{clientName}</strong>
          </div>
          <div className="brand-col">
            <p className="brand">Книжка</p>
            <p className="balance">{me ? `${me.books_balance} кн.` : ""}</p>
          </div>
        </div>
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
            <StoryVoice
              value={problem}
              onChange={setProblem}
              placeholder={storyClass?.hint || "Что происходит у вас"}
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

        {step === "hero" && (creating || !hasSaved) && (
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
              <div className="art-fallback" />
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

        {step === "hero" && !creating && hasSaved && editor && (
          <div className="child">
            <label className="name-label" htmlFor="edit-name">
              Имя
            </label>
            <input
              id="edit-name"
              className="name-input"
              value={editName}
              placeholder="Имя"
              onChange={(event) => setEditName(event.target.value)}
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
                  className={`age ${editAge === age ? "on" : ""}`}
                  onClick={() => setEditAge((current) => (current === age ? "" : age))}
                >
                  {age}
                </button>
              ))}
            </div>
            <div className="edit-photo">
              <img src={editPhotoUrl || editor.photo_url} alt="" />
              <label className="photo-btn">
                {editPhoto ? "Другое фото" : "Заменить фото"}
                <input
                  type="file"
                  accept="image/*"
                  onChange={(event) => setEditPhoto(event.target.files?.[0] ?? null)}
                />
              </label>
            </div>
            <p className="quiet">Новое фото заменит портреты. Они появятся в следующей книге.</p>
          </div>
        )}

        {step === "hero" && !creating && hasSaved && !editor && (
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
                      className={`look-card ${
                        characterId === character.id && pickedStyleId === look.style_id ? "on" : ""
                      }`}
                      onClick={() => chooseLook(character, look.style_id)}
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
                      className={`look-card ${
                        characterId === character.id && pickedStyleId === null ? "on" : ""
                      }`}
                      onClick={() => chooseDraft(character)}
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
                    <button type="button" onClick={() => beginEdit(character)}>
                      Изменить
                    </button>
                    <button type="button" className="remove" onClick={() => setPendingDelete(character.id)}>
                      Удалить
                    </button>
                  </div>
                </section>
              );
            })}
            <button type="button" className="ghost" onClick={startCreate}>
              Другой ребёнок
            </button>
          </div>
        )}

        {step === "style" && (
          <StyleGallery styles={styles} styleId={styleId} onSelect={setStyleId} />
        )}

        {step === "confirm" && (
          <div className="confirm">
            <BookCover image={preview} title={classTitle} photo={portraitUrl} />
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
              <li>
                <span>Баланс</span>
                <strong>{me ? `${me.books_balance} кн.` : "—"}</strong>
              </li>
              {problem.trim() && (
                <li className="story">
                  <span>История</span>
                  <strong>{problem.trim()}</strong>
                </li>
              )}
            </ul>
            {!creditsLeft && (
              <p className="note">На балансе нет книг. Оплатите пакет в боте — и можно собрать эту историю.</p>
            )}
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
              photo={portraitUrl}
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
                <button type="button" className="ghost" onClick={startAnother}>
                  Новая сказка
                </button>
              </div>
            )}
            {order.status === "failed" && <p className="error">{order.error_message}</p>}
          </div>
        )}
      </main>

      {error && <p className="error banner">{error}</p>}

      {step !== "wait" && (
        <footer className="dock">
          {editor ? (
            <button type="button" className="back" onClick={closeEditor} disabled={loading}>
              Отмена
            </button>
          ) : (
            (step !== "hero" || (creating && hasSaved)) && (
              <button type="button" className="back" onClick={goBack}>
                Назад
              </button>
            )
          )}
          <button
            type="button"
            className="primary"
            disabled={editor ? editName.trim().length < 2 || loading : !canAdvance || loading}
            onClick={editor ? () => void saveEdit() : goNext}
          >
            {editor
              ? loading
                ? "Сохраняем…"
                : "Сохранить"
              : step === "confirm"
                ? loading
                  ? "Отправляем…"
                  : creditsLeft
                    ? "Создать книгу"
                    : "Нужна оплата"
                : loading
                  ? "Сохраняем…"
                  : "Дальше"}
          </button>
        </footer>
      )}

      {deleting && (
        <div className="sheet-back" onClick={() => !loading && setPendingDelete(null)}>
          <div
            className="sheet"
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-title"
            onClick={(event) => event.stopPropagation()}
          >
            <h2 id="delete-title">Удалить {deleting.name}?</h2>
            <p>Ребёнок исчезнет из списка. Уже собранные книги останутся.</p>
            <div className="dock">
              <button type="button" className="back" onClick={() => setPendingDelete(null)} disabled={loading}>
                Оставить
              </button>
              <button
                type="button"
                className="primary danger"
                onClick={() => void removeHero(deleting)}
                disabled={loading}
              >
                {loading ? "Удаляем…" : "Удалить"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Arrival() {
  return (
    <div className="arrival" aria-hidden="true">
      <img src={plate} alt="" />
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
