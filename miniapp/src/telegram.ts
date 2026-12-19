export type TelegramUser = {
  id: number;
  first_name?: string;
  last_name?: string;
  username?: string;
  photo_url?: string;
  language_code?: string;
};

const DEV_USER = {
  id: 900001,
  first_name: "Dev",
  last_name: "User",
  username: "devuser",
  language_code: typeof navigator !== "undefined" ? navigator.language : "ru",
};

function devInitData(): string {
  const user = encodeURIComponent(JSON.stringify(DEV_USER));
  const authDate = Math.floor(Date.now() / 1000);
  return `user=${user}&auth_date=${authDate}&hash=dev-local-preview`;
}

function isLocalPreview(): boolean {
  const host = window.location.hostname;
  return host === "localhost" || host === "127.0.0.1" || host === "[::1]" || host === "::1";
}

export function getInitData(): string {
  const tg = window.Telegram?.WebApp;
  if (tg?.initData) return tg.initData;
  if (import.meta.env.DEV || import.meta.env.VITE_DEV_INIT_DATA || isLocalPreview()) {
    return import.meta.env.VITE_DEV_INIT_DATA || devInitData();
  }
  return "";
}

export function getTelegramUser(): TelegramUser | null {
  const unsafe = window.Telegram?.WebApp?.initDataUnsafe?.user;
  if (unsafe?.id && unsafe.first_name) return unsafe;
  const initData = getInitData();
  if (!initData) return null;
  const raw = new URLSearchParams(initData).get("user");
  if (!raw) return null;
  try {
    const user = JSON.parse(raw) as TelegramUser;
    return user?.id ? user : null;
  } catch {
    return null;
  }
}

export function ready(): void {
  window.Telegram?.WebApp?.ready();
  window.Telegram?.WebApp?.expand();
  calmMotion();
}

export function calmMotion(): void {
  const lowEnd = /Telegram-Android\/.*;\s*LOW\)/.test(navigator.userAgent);
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (lowEnd || reduce) document.documentElement.dataset.motion = "off";
}

function applyChromeTop(): void {
  const app = window.Telegram?.WebApp;
  const top = (app?.safeAreaInset?.top ?? 0) + (app?.contentSafeAreaInset?.top ?? 0);
  document.documentElement.style.setProperty("--chrome-top", top > 0 ? `${top}px` : "56px");
}

function isFieldFocus(target: EventTarget | null): boolean {
  if (typeof HTMLTextAreaElement !== "undefined" && target instanceof HTMLTextAreaElement) return true;
  if (typeof HTMLInputElement === "undefined" || !(target instanceof HTMLInputElement)) return false;
  return target.type !== "checkbox" && target.type !== "file" && target.type !== "radio";
}

function stableHeight(): number {
  const telegram = window.Telegram?.WebApp?.viewportStableHeight ?? 0;
  if (telegram >= 80 && telegram < 10000) return Math.round(telegram);
  return Math.round(window.innerHeight);
}

function viewportSlice(): { height: number; offset: number } | null {
  const stable = stableHeight();
  const viewport = window.visualViewport;
  const vvHeight = viewport && viewport.height >= 80 ? Math.round(viewport.height) : 0;
  const tg = window.Telegram?.WebApp;
  const tgHeight =
    tg && typeof tg.viewportHeight === "number" && tg.viewportHeight >= 80 ? Math.round(tg.viewportHeight) : 0;
  const shrunk = [vvHeight, tgHeight].filter((value) => value >= 80 && value < stable - 24);
  if (shrunk.length === 0) return null;
  const offset = viewport ? Math.max(0, Math.round(viewport.offsetTop)) : 0;
  return { height: Math.min(...shrunk), offset };
}

function keyboardOpen(): boolean {
  const slice = viewportSlice();
  return slice != null && slice.height < stableHeight() - 80;
}

function setKeyboard(open: boolean): void {
  if (open) document.documentElement.dataset.keyboard = "open";
  else document.documentElement.removeAttribute("data-keyboard");
}

function pinPage(): void {
  window.scrollTo(0, 0);
  document.documentElement.scrollTop = 0;
  document.body.scrollTop = 0;
}

function fieldFocused(): boolean {
  return isFieldFocus(document.activeElement);
}

function paintLayout(height: number, offset: number, open: boolean): void {
  const root = document.documentElement;
  if (height >= 80) root.style.setProperty("--app-height", `${height}px`);
  root.style.setProperty("--vv-offset", `${offset}px`);
  setKeyboard(open);
}

/** Пока клавиатура закрывается после смены шага, высоту не сжимаем второй раз. */
let holdFullUntil = 0;

function holdFullLayout(): boolean {
  if (!holdFullUntil) return false;
  if (Date.now() >= holdFullUntil || (!keyboardOpen() && !fieldFocused())) {
    holdFullUntil = 0;
    return false;
  }
  pinPage();
  paintLayout(stableHeight(), 0, false);
  return true;
}

function applyLayout(): void {
  if (holdFullLayout()) return;
  // Keep the dc6a69e behavior: Telegram can report full height during text input.
  const open = fieldFocused() || keyboardOpen();
  const slice = open ? viewportSlice() : null;
  if (!slice) pinPage();
  paintLayout(slice?.height ?? stableHeight(), slice?.offset ?? 0, open);
  const field = document.activeElement;
  if (!isFieldFocus(field)) return;
  const stage = field?.closest?.<HTMLElement>(".stage");
  if (!field || !stage) return;
  const bounds = stage.getBoundingClientRect();
  const input = field.getBoundingClientRect();
  const top = bounds.top + 12;
  const bottom = bounds.bottom - 12;
  if (input.top < top || input.height > bottom - top) stage.scrollTop += input.top - top;
  else if (input.bottom > bottom) stage.scrollTop += input.bottom - bottom;
}

export function releaseKeyboard(): void {
  if (typeof document === "undefined" || typeof window === "undefined") return;
  const active = document.activeElement;
  const covered = isFieldFocus(active) || keyboardOpen() || document.documentElement.dataset.keyboard === "open";
  if (!covered) return;
  holdFullUntil = Date.now() + 800;
  pinPage();
  paintLayout(stableHeight(), 0, false);
  if (typeof HTMLElement !== "undefined" && active instanceof HTMLElement && isFieldFocus(active)) active.blur();
}

export function bindViewport(): () => void {
  const app = window.Telegram?.WebApp;
  applyChromeTop();
  let revealTimer = 0;
  const onViewport = () => applyLayout();
  const onFocusIn = (event: FocusEvent) => {
    if (!isFieldFocus(event.target)) return;
    holdFullUntil = 0;
    applyLayout();
  };
  const onFocusOut = () => {
    window.clearTimeout(revealTimer);
    revealTimer = window.setTimeout(() => {
      if (typeof document === "undefined" || typeof window === "undefined") return;
      applyLayout();
    }, 320);
  };
  applyLayout();
  window.visualViewport?.addEventListener("resize", onViewport);
  window.visualViewport?.addEventListener("scroll", onViewport);
  document.addEventListener("focusin", onFocusIn);
  document.addEventListener("focusout", onFocusOut);
  if (!app?.onEvent || !app.offEvent) {
    return () => {
      window.clearTimeout(revealTimer);
      window.visualViewport?.removeEventListener("resize", onViewport);
      window.visualViewport?.removeEventListener("scroll", onViewport);
      document.removeEventListener("focusin", onFocusIn);
      document.removeEventListener("focusout", onFocusOut);
    };
  }
  const onChange = (payload: { isStateStable?: boolean }) => {
    if (payload?.isStateStable) applyLayout();
  };
  app.onEvent("viewportChanged", onChange);
  app.onEvent("safeAreaChanged", applyChromeTop);
  app.onEvent("contentSafeAreaChanged", applyChromeTop);
  return () => {
    app.offEvent?.("viewportChanged", onChange);
    app.offEvent?.("safeAreaChanged", applyChromeTop);
    app.offEvent?.("contentSafeAreaChanged", applyChromeTop);
    window.clearTimeout(revealTimer);
    window.visualViewport?.removeEventListener("resize", onViewport);
    window.visualViewport?.removeEventListener("scroll", onViewport);
    document.removeEventListener("focusin", onFocusIn);
    document.removeEventListener("focusout", onFocusOut);
  };
}

export function tapHaptic(): void {
  window.Telegram?.WebApp?.HapticFeedback?.impactOccurred("light");
}

export function closeMiniApp(): void {
  window.Telegram?.WebApp?.close?.();
}

export function openTelegramLink(url: string): void {
  const app = window.Telegram?.WebApp;
  if (app?.openTelegramLink) {
    app.openTelegramLink(url);
    return;
  }
  window.open(url, "_blank", "noopener");
}
