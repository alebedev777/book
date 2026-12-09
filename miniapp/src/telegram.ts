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

function visibleHeight(): number {
  const viewport = window.visualViewport;
  const telegram = window.Telegram?.WebApp?.viewportStableHeight ?? 0;
  const seen = viewport && viewport.height >= 80 ? viewport.height : telegram;
  return seen >= 80 ? Math.round(seen) : 0;
}

function typingNow(): boolean {
  const active = document.activeElement;
  return active instanceof HTMLInputElement || active instanceof HTMLTextAreaElement;
}

function hideChrome(): void {
  document.documentElement.dataset.keyboard = "open";
}

function showChrome(height: number): void {
  if (height >= 80) {
    document.documentElement.style.setProperty("--app-height", `${height}px`);
  }
  document.documentElement.removeAttribute("data-keyboard");
}

export function bindViewport(): () => void {
  const app = window.Telegram?.WebApp;
  applyChromeTop();
  let full = 0;
  let covered = false;
  let revealTimer = 0;
  const apply = (stable: boolean) => {
    if (!stable) return;
    const height = visibleHeight();
    if (height < 80) return;
    if (typingNow()) {
      covered = true;
      hideChrome();
      return;
    }
    if (covered && full > 0 && height < full - 40) return;
    window.clearTimeout(revealTimer);
    full = Math.max(full, height);
    covered = false;
    showChrome(full);
  };
  const onViewport = () => apply(true);
  const onFocusIn = (event: FocusEvent) => {
    const target = event.target;
    if (target instanceof HTMLTextAreaElement) {
      covered = true;
      hideChrome();
      return;
    }
    if (!(target instanceof HTMLInputElement)) return;
    if (target.type === "checkbox" || target.type === "file" || target.type === "radio") return;
    covered = true;
    hideChrome();
  };
  const onFocusOut = () => {
    window.clearTimeout(revealTimer);
    revealTimer = window.setTimeout(() => {
      if (typingNow()) return;
      apply(true);
    }, 420);
  };
  apply(true);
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
    if (payload?.isStateStable) apply(true);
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

export function openTelegramLink(url: string): void {
  const app = window.Telegram?.WebApp;
  if (app?.openTelegramLink) {
    app.openTelegramLink(url);
    return;
  }
  window.open(url, "_blank", "noopener");
}