import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  createCharacter,
  createOrder,
  deleteCharacter,
  fetchBooks,
  fetchDoors,
  fetchMe,
  fetchReferrals,
  fetchStyles,
  getOrder,
  updateCharacter,
  type BookCard,
  type Character,
  type Door,
  type Me,
  type Order,
  type Referrals,
  type Style,
} from "./api";
import { Arrival } from "./Arrival";
import { DEMO_BOOKS, DEMO_ME, DEMO_REFERRALS, isDemo } from "./demo";
import { FALLBACK_STYLES, LOCAL_DOORS } from "./catalog";
import { DeleteSheet } from "./DeleteSheet";
import { BooksPanel, ProfilePanel, ReferralsPanel } from "./panels";
import { stylePreview } from "./previews";
import { ClassStep } from "./steps/ClassStep";
import { ConfirmStep } from "./steps/ConfirmStep";
import { DetailStep } from "./steps/DetailStep";
import { DoorStep } from "./steps/DoorStep";
import { HeroStep } from "./steps/HeroStep";
import { PhotoStep } from "./steps/PhotoStep";
import { WaitStep } from "./steps/WaitStep";
import { StyleGallery } from "./StyleGallery";
import { bindViewport, getInitData, getTelegramUser, ready } from "./telegram";
import {
  bookFlow,
  compressImage,
  coverPortraitUrl,
  explain,
  latestReadyLook,
  SCENES,
  STEP_COPY,
  TELEGRAM_HINT,
  type Register,
  type Scene,
  type Step,
} from "./wizard";
import { WizardDock, WizardHeader, type Panel } from "./WizardChrome";

const FIELD_BLOCK = ".suggest, .child, .story-voice, .own-line";
const FOCUS_GAP = 14;
const KEYBOARD_MIN = 48;

let shiftTarget = 0;
let dockTarget = 0;
let focusLockedUntil = 0;

function isTextField(node: EventTarget | null): node is HTMLElement {
  if (node instanceof HTMLTextAreaElement) return true;
  if (!(node instanceof HTMLInputElement)) return false;
  return node.type !== "checkbox" && node.type !== "file" && node.type !== "radio";
}

function fieldBlock(node: HTMLElement): HTMLElement {
  const block = node.closest(FIELD_BLOCK);
  return block instanceof HTMLElement ? block : node;
}

function focusKind(block: HTMLElement): "suggest" | "child" | "fields" | "" {
  if (block.classList.contains("suggest")) return "suggest";
  if (block.classList.contains("child")) return "child";
  if (block.classList.contains("story-voice") || block.classList.contains("own-line")) return "fields";
  return "";
}

function keyboardInset(): number {
  const viewport = window.visualViewport;
  const layout = window.innerHeight;
  const fromViewport =
    viewport && viewport.height >= 80 ? Math.max(0, layout - viewport.height - viewport.offsetTop) : 0;
  const full =
    Number.parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--app-height")) || layout;
  const telegram = window.Telegram?.WebApp?.viewportStableHeight ?? 0;
  const fromTelegram = telegram > 80 && full - telegram > KEYBOARD_MIN ? full - telegram : 0;
  return Math.max(fromViewport, fromTelegram);
}

function keyboardCover(): number {
  const measured = keyboardInset();
  if (measured >= KEYBOARD_MIN) return measured;
  return Math.round(window.innerHeight * 0.48);
}

function clearFocus(): void {
  shiftTarget = 0;
  dockTarget = 0;
  focusLockedUntil = 0;
  const root = document.documentElement;
  delete root.dataset.focus;
  root.style.setProperty("--focus-shift", "0px");
  root.style.setProperty("--dock-lift", "0px");
}

function placeField(node: HTMLElement | null, force = false): void {
  if (!node?.isConnected) {
    clearFocus();
    return;
  }
  const block = fieldBlock(node);
  const kind = focusKind(block);
  if (!kind) return;
  const root = document.documentElement;
  root.dataset.focus = kind;
  if (!force && performance.now() < focusLockedUntil) return;

  const chrome = Number.parseFloat(getComputedStyle(root).getPropertyValue("--chrome-top")) || 56;
  const limit = window.innerHeight - keyboardCover() - FOCUS_GAP;
  const blockRect = block.getBoundingClientRect();
  const naturalTop = blockRect.top + shiftTarget;
  const naturalBottom = blockRect.bottom + shiftTarget;
  let contentBottom = naturalBottom;
  let layoutRise = 0;
  if (kind === "suggest") {
    const body = block.querySelector(".suggest-body");
    const button = block.parentElement?.querySelector(".suggest-button");
    if (body instanceof HTMLElement) {
      layoutRise = button instanceof HTMLElement ? button.getBoundingClientRect().height : 0;
      contentBottom = Math.max(naturalBottom, naturalTop - layoutRise + body.scrollHeight);
    }
  }
  const maxShift = Math.max(0, Math.round(naturalTop - layoutRise - chrome - 8));

  let nextShift = 0;
  let nextDock = 0;
  if (kind === "suggest") {
    nextShift = Math.min(maxShift, Math.max(0, Math.round(contentBottom + FOCUS_GAP - limit)));
  } else {
    const dock = document.querySelector(".dock");
    const dockVisible = dock instanceof HTMLElement && !dock.classList.contains("off");
    if (dockVisible) {
      const dockRect = dock.getBoundingClientRect();
      const naturalDockBottom = dockRect.bottom + dockTarget;
      nextDock = Math.max(0, Math.round(naturalDockBottom - limit));
      const dockTop = naturalDockBottom - nextDock - dockRect.height;
      nextShift = Math.min(maxShift, Math.max(0, Math.round(naturalBottom + FOCUS_GAP - dockTop)));
    } else {
      nextShift = Math.min(maxShift, Math.max(0, Math.round(naturalBottom + FOCUS_GAP - limit)));
    }
  }

  if (Math.abs(nextShift - shiftTarget) < 8 && Math.abs(nextDock - dockTarget) < 8) return;
  shiftTarget = nextShift;
  dockTarget = nextDock;
  focusLockedUntil = performance.now() + 340;
  root.style.setProperty("--focus-shift", `${nextShift}px`);
  root.style.setProperty("--dock-lift", `${nextDock}px`);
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
  const [panel, setPanel] = useState<Panel | null>(null);
  const [panelWait, setPanelWait] = useState<Panel | null>(null);
  const [books, setBooks] = useState<BookCard[] | null>(null);
  const [booksError, setBooksError] = useState<string | null>(null);
  const [referrals, setReferrals] = useState<Referrals | null>(null);
  const [keyboard, setKeyboard] = useState(false);

  const initData = useMemo(() => getInitData(), []);
  const telegramUser = useMemo(() => getTelegramUser(), []);
  const demo = useMemo(() => isDemo(), []);
  const goNextRef = useRef<() => void>(() => {});
  const editingRef = useRef(false);

  useEffect(() => {
    ready();
    const unbindViewport = bindViewport();
    if (demo) {
      setMe(DEMO_ME);
      setBooks(DEMO_BOOKS);
      setReferrals(DEMO_REFERRALS);
      setProfileReady(true);
      return () => unbindViewport();
    }
    let cancelled = false;
    fetchBooks(initData)
      .then((next) => {
        if (!cancelled) setBooks(next);
      })
      .catch((reason) => {
        if (cancelled) return;
        setBooks([]);
        setBooksError(explain(reason));
      });
    fetchReferrals(initData)
      .then((next) => {
        if (!cancelled) setReferrals(next);
      })
      .catch(() => {
        if (!cancelled) setReferrals({ count: 0, invited: [] });
      });
    const started = performance.now();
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
        unbindViewport();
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
      unbindViewport();
    };
  }, [initData, demo]);

  useEffect(() => {
    let timer = 0;
    let settle = 0;
    let observer: ResizeObserver | null = null;
    let stage: HTMLElement | null = null;
    const sync = () => {
      const active = document.activeElement;
      if (!isTextField(active)) {
        placeField(null);
        return;
      }
      placeField(active);
    };
    const followStage = () => {
      const next = document.querySelector(".stage");
      if (!(next instanceof HTMLElement) || next === stage) return;
      stage?.removeEventListener("scroll", sync);
      stage = next;
      stage.addEventListener("scroll", sync, { passive: true });
    };
    const watch = (node: HTMLElement) => {
      observer?.disconnect();
      observer = new ResizeObserver(() => {
        if (document.activeElement === node) placeField(node);
      });
      observer.observe(fieldBlock(node));
    };
    const onFocusIn = (event: FocusEvent) => {
      if (!isTextField(event.target)) return;
      const target = event.target;
      window.clearTimeout(timer);
      window.clearTimeout(settle);
      setKeyboard(true);
      followStage();
      watch(target);
      placeField(target, true);
      settle = window.setTimeout(() => {
        if (document.activeElement === target) placeField(target, true);
      }, 340);
    };
    const onFocusOut = (event: FocusEvent) => {
      window.clearTimeout(timer);
      window.clearTimeout(settle);
      const fromSuggest = event.target instanceof Element && Boolean(event.target.closest(".suggest"));
      timer = window.setTimeout(() => {
        if (isTextField(document.activeElement)) return;
        observer?.disconnect();
        setKeyboard(false);
        placeField(null);
      }, fromSuggest ? 200 : 180);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Enter" || event.shiftKey) return;
      const target = event.target;
      if (!(target instanceof HTMLInputElement)) return;
      if (target.classList.contains("name-input")) {
        event.preventDefault();
        const scope = target.closest(".child") ?? document;
        scope.querySelector<HTMLInputElement>(".age-input")?.focus();
        return;
      }
      if (target.classList.contains("age-input") && !editingRef.current) {
        event.preventDefault();
        target.blur();
        goNextRef.current();
      }
    };
    document.addEventListener("focusin", onFocusIn);
    document.addEventListener("focusout", onFocusOut);
    document.addEventListener("keydown", onKey);
    window.visualViewport?.addEventListener("resize", sync);
    window.visualViewport?.addEventListener("scroll", sync);
    window.Telegram?.WebApp?.onEvent?.("viewportChanged", sync);
    return () => {
      window.clearTimeout(timer);
      window.clearTimeout(settle);
      observer?.disconnect();
      stage?.removeEventListener("scroll", sync);
      document.removeEventListener("focusin", onFocusIn);
      document.removeEventListener("focusout", onFocusOut);
      document.removeEventListener("keydown", onKey);
      window.visualViewport?.removeEventListener("resize", sync);
      window.visualViewport?.removeEventListener("scroll", sync);
      window.Telegram?.WebApp?.offEvent?.("viewportChanged", sync);
    };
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
      const look = latestReadyLook(character);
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
  const needsPhoto = showCreateForm;
  const FLOW = bookFlow(needsPhoto);
  const selectedCharacter = savedCharacters.find((item) => item.id === characterId) ?? null;
  const portraitUrl = coverPortraitUrl(selectedCharacter, photoUrl, creating);

  const canDoorNext = doorId !== null;
  const canClassNext =
    storyClass !== null &&
    (storyClass.who.length === 0 || whoId !== null || whoOwn.length >= 2) &&
    (!storyClass.ask_scene || sceneId !== null || sceneOwn.length >= 2);
  const canStyleNext = styleId !== null;
  const registerLabel = register === "wonder" ? "Волшебство" : "Как в жизни";
  const canHeroNext = showCreateForm ? childName.trim().length >= 2 : characterId !== null;
  const canPhotoNext = photo !== null && consent;
  const paymentsOn = me?.payments_enabled ?? false;
  const creditsLeft = !paymentsOn || (me?.books_balance ?? 0) > 0;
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
      setError(TELEGRAM_HINT);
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
      setError(TELEGRAM_HINT);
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
      setError(TELEGRAM_HINT);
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
        current && current.payments_enabled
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
      setError(TELEGRAM_HINT);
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
          payments_enabled: current?.payments_enabled ?? false,
          locale: current?.locale,
          support_username: current?.support_username,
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

  goNextRef.current = goNext;
  editingRef.current = editor !== null;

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
  const panelCopy = {
    books: { title: "Мои книги", lede: "Нажмите книгу — PDF придёт в чат." },
    referrals: { title: "Приглашения", lede: "Кого вы позвали, и ссылка, которой можно делиться." },
    profile: { title: "Профиль", lede: "Книги, поддержка и ваши идеи." },
  } as const;
  const copy = panel
    ? panelCopy[panel]
    : step === "wait"
      ? {
          title: order?.status === "done" ? "Книга готова" : "Книга собирается",
          lede:
            order?.status === "done"
              ? "Страницы можно посмотреть здесь, PDF также придёт в чат с ботом."
              : "Можно закрыть приложение — готовый PDF придёт в чат с ботом.",
        }
      : {
          title: picking ? "Кто в книге?" : STEP_COPY[step].title,
          lede:
            step === "detail" && storyClass?.fact_stands
              ? "Можно ничего не писать. Волшебство в этой истории не отменяет то, что случилось."
              : picking
                ? "Выберите готового героя или добавьте другого ребёнка."
                : STEP_COPY[step].lede,
        };
  const stepNumber = !panel && step !== "wait" && FLOW.indexOf(step) >= 0 ? FLOW.indexOf(step) + 1 : null;

  function screenReady(next: Panel) {
    if (next === "referrals") return referrals !== null;
    return books !== null;
  }

  function openPanel(next: Panel) {
    if (panel === next) {
      setPanelWait(null);
      setPanel(null);
      return;
    }
    if (screenReady(next)) {
      setPanelWait(null);
      setPanel(next);
      return;
    }
    setPanelWait(next);
  }

  function openFlow() {
    setPanelWait(null);
    if (panel === null) return;
    setPanel(null);
  }

  useEffect(() => {
    if (!panelWait) return;
    const ready = panelWait === "referrals" ? referrals !== null : books !== null;
    if (!ready) return;
    setPanel(panelWait);
    setPanelWait(null);
  }, [panelWait, books, referrals]);
  const clientName = me?.user.first_name || telegramUser?.first_name || "Вы";
  const clientPhoto = me?.user.photo_url || telegramUser?.photo_url || null;

  if (!profileReady) {
    return (
      <div className="app arrival-app">
        <Arrival />
      </div>
    );
  }

  return (
    <div className={keyboard ? "app keyboard" : "app"}>
      <WizardHeader title={copy.title} lede={copy.lede} stepNumber={stepNumber} stepCount={FLOW.length} />

      <main className={panelWait ? "stage waiting" : "stage"}>
        <div className="step-pane">
        {panel === "books" && books && <BooksPanel initData={initData} books={books} loadError={booksError} />}
        {panel === "referrals" && referrals && (
          <ReferralsPanel data={referrals} link={me?.referral_link || ""} />
        )}
        {panel === "profile" && books && <ProfilePanel initData={initData} me={me} generated={books.length} />}

        {panel === null && step === "door" && <DoorStep doors={doors} doorId={doorId} onChoose={chooseDoor} />}

        {panel === null && step === "class" && door && (
          <ClassStep
            door={door}
            classId={classId}
            whoId={whoId}
            whoCustom={whoCustom}
            sceneId={sceneId}
            sceneCustom={sceneCustom}
            onChooseClass={chooseClass}
            onWho={(id) => {
              setWhoId(id);
              setWhoCustom("");
            }}
            onWhoCustom={(value) => {
              setWhoCustom(value);
              if (value.trim()) setWhoId(null);
            }}
            onScene={(id) => {
              setSceneId(id);
              setSceneCustom("");
            }}
            onSceneCustom={(value) => {
              setSceneCustom(value);
              if (value.trim()) setSceneId(null);
            }}
          />
        )}

        {panel === null && step === "detail" && (
          <DetailStep
            problem={problem}
            hint={storyClass?.hint || "Что происходит у вас"}
            register={register}
            onProblem={setProblem}
            onRegister={setRegister}
          />
        )}

        {panel === null && step === "hero" && (
          <HeroStep
            creating={creating}
            hasSaved={hasSaved}
            editor={editor}
            savedCharacters={savedCharacters}
            characterId={characterId}
            pickedStyleId={pickedStyleId}
            childName={childName}
            childAge={childAge}
            editName={editName}
            editAge={editAge}
            editPhoto={editPhoto}
            editPhotoUrl={editPhotoUrl}
            onChildName={setChildName}
            onChildAge={setChildAge}
            onEditName={setEditName}
            onEditAge={setEditAge}
            onEditPhoto={setEditPhoto}
            onChooseLook={chooseLook}
            onChooseDraft={chooseDraft}
            onBeginEdit={beginEdit}
            onAskDelete={setPendingDelete}
            onStartCreate={startCreate}
          />
        )}

        {panel === null && step === "photo" && (
          <PhotoStep photoUrl={photoUrl} consent={consent} onPhoto={setPhoto} onConsent={setConsent} />
        )}

        {panel === null && step === "style" && <StyleGallery styles={styles} styleId={styleId} onSelect={setStyleId} />}

        {panel === null && step === "confirm" && (
          <ConfirmStep
            preview={preview}
            classTitle={classTitle}
            portraitUrl={portraitUrl}
            childName={childName}
            childAge={childAge}
            door={door}
            whoTitle={whoTitle}
            sceneTitle={sceneTitle}
            styleTitle={styleTitle}
            registerLabel={registerLabel}
            me={me}
            problem={problem}
            creditsLeft={creditsLeft}
            paymentsEnabled={paymentsOn}
            offlineCatalog={offlineCatalog}
          />
        )}

        {panel === null && step === "wait" && order && (
          <WaitStep
            order={order}
            preview={preview}
            classTitle={classTitle}
            portraitUrl={portraitUrl}
            onAnother={startAnother}
          />
        )}
        </div>
      </main>

      {error && <p className="error banner">{error}</p>}

      <WizardDock
        editing={editor !== null}
        loading={loading}
        step={step}
        showBack={step !== "wait" && (step !== "hero" || (creating && hasSaved))}
        canSave={editName.trim().length >= 2}
        canAdvance={canAdvance}
        creditsLeft={creditsLeft}
        onCancel={closeEditor}
        onSave={() => void saveEdit()}
        onBack={goBack}
        onNext={goNext}
        panel={panel}
        clientName={clientName}
        clientPhoto={clientPhoto}
        showStepActions={step !== "wait"}
        onOpenPanel={openPanel}
        onOpenFlow={openFlow}
      />

      {deleting && (
        <DeleteSheet
          character={deleting}
          loading={loading}
          onKeep={() => setPendingDelete(null)}
          onDelete={() => void removeHero(deleting)}
        />
      )}
    </div>
  );
}
