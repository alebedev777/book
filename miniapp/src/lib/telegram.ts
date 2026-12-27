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
  if (import.meta.env.DEV || isLocalPreview()) {
    return import.meta.env.VITE_DEV_INIT_DATA || devInitData();
  }
  return "";
}

function optionalString(value: unknown): string | undefined {
  return typeof value === "string" ? value : undefined;
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function parseTelegramUser(value: unknown): TelegramUser | null {
  if (!isObject(value) || typeof value.id !== "number") return null;
  return {
    id: value.id,
    first_name: optionalString(value.first_name),
    last_name: optionalString(value.last_name),
    username: optionalString(value.username),
    photo_url: optionalString(value.photo_url),
    language_code: optionalString(value.language_code),
  };
}

export function getTelegramUser(): TelegramUser | null {
  const unsafe = parseTelegramUser(window.Telegram?.WebApp?.initDataUnsafe?.user);
  if (unsafe?.first_name) return unsafe;
  const initData = getInitData();
  if (!initData) return null;
  const raw = new URLSearchParams(initData).get("user");
  if (!raw) return null;
  try {
    return parseTelegramUser(JSON.parse(raw));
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

// Some WebViews resize both the layout and visual viewport for the keyboard.
let editingHeight = 0;
let editingWidth = 0;

function viewportSlice(): { height: number; offset: number; covered: number } | null {
  const stable = Math.max(stableHeight(), editingWidth === window.innerWidth ? editingHeight : 0);
  const viewport = window.visualViewport;
  const vvHeight = viewport && viewport.height >= 80 ? Math.round(viewport.height) : 0;
  const tg = window.Telegram?.WebApp;
  const tgHeight =
    tg && typeof tg.viewportHeight === "number" && tg.viewportHeight >= 80 ? Math.round(tg.viewportHeight) : 0;
  const height = [vvHeight, tgHeight, window.innerHeight].find(value => value >= 80 && value < stable - 24);
  if (!height) return null;
  const offset = viewport ? Math.max(0, Math.round(viewport.offsetTop)) : 0;
  return { height, offset, covered: stable - height };
}

function keyboardOpen(): boolean {
  const slice = viewportSlice();
  return slice != null && slice.covered > 80;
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

let paintedCover = 0;
let restoreTimer: number | undefined;

function endRestore(): void {
  window.clearTimeout(restoreTimer);
  delete document.documentElement.dataset.keyboardRestoring;
}

function paintLayout(height: number, offset: number, open: boolean, covered = 0): void {
  const root = document.documentElement;
  // Native resize frames already animate the layout. Ease only coarse closing jumps.
  if (paintedCover - covered > 80) {
    endRestore();
    root.dataset.keyboardRestoring = "true";
    restoreTimer = window.setTimeout(endRestore, 220);
  } else if (covered > paintedCover) {
    endRestore();
  }
  paintedCover = covered;
  if (height >= 80) root.style.setProperty("--app-height", `${height}px`);
  root.style.setProperty("--vv-offset", `${offset}px`);
  root.style.setProperty("--keyboard-cover", `${covered}px`);
  setKeyboard(open);
}

// A step change releases navigation immediately, even while the viewport is recovering.
let releasedUntil = 0;

function applyLayout(): void {
  const slice = viewportSlice();
  const released = Date.now() < releasedUntil;
  if (!slice && !fieldFocused()) releasedUntil = 0;
  if (fieldFocused() && !editingHeight) {
    editingWidth = window.innerWidth;
    editingHeight = stableHeight();
  }
  const cover = slice?.covered ?? 0;
  const shrunk = slice != null && editingHeight > 0 && editingHeight - slice.height > 48;
  const open = !released && cover > 80 && shrunk;
  if (!slice && !fieldFocused()) {
    editingHeight = 0;
    if (window.scrollY) pinPage();
  }
  paintLayout(slice?.height ?? stableHeight(), slice?.offset ?? 0, open, slice?.covered);
  if (!slice || released) return;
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
  releasedUntil = Date.now() + 800;
  setKeyboard(false);
  applyLayout();
  if (typeof HTMLElement !== "undefined" && active instanceof HTMLElement && isFieldFocus(active)) active.blur();
}

export function bindViewport(): () => void {
  const app = window.Telegram?.WebApp;
  applyChromeTop();
  let revealTimer = 0;
  let frame: number | null = null;
  const onViewport = () => {
    if (frame !== null) return;
    frame = window.requestAnimationFrame(() => {
      frame = null;
      applyLayout();
    });
  };
  const onFocusIn = (event: FocusEvent) => {
    if (!isFieldFocus(event.target)) return;
    window.clearTimeout(revealTimer);
    releasedUntil = 0;
    endRestore();
    if (!editingHeight || editingWidth !== window.innerWidth) {
      editingWidth = window.innerWidth;
      editingHeight = stableHeight();
    }
    onViewport();
  };
  const onFocusOut = () => {
    window.clearTimeout(revealTimer);
    revealTimer = window.setTimeout(onViewport, 320);
  };
  applyLayout();
  window.visualViewport?.addEventListener("resize", onViewport);
  window.visualViewport?.addEventListener("scroll", onViewport);
  document.addEventListener("focusin", onFocusIn);
  document.addEventListener("focusout", onFocusOut);
  const onChange = (payload: { isStateStable?: boolean }) => {
    if (payload?.isStateStable) onViewport();
  };
  app?.onEvent?.("viewportChanged", onChange);
  app?.onEvent?.("safeAreaChanged", applyChromeTop);
  app?.onEvent?.("contentSafeAreaChanged", applyChromeTop);
  return () => {
    app?.offEvent?.("viewportChanged", onChange);
    app?.offEvent?.("safeAreaChanged", applyChromeTop);
    app?.offEvent?.("contentSafeAreaChanged", applyChromeTop);
    window.clearTimeout(revealTimer);
    if (frame !== null) window.cancelAnimationFrame(frame);
    editingHeight = 0;
    releasedUntil = 0;
    paintedCover = 0;
    endRestore();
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
