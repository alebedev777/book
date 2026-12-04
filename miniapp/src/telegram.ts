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

export function bindViewport(): () => void {
  const app = window.Telegram?.WebApp;
  applyChromeTop();
  let full = 0;
  const apply = (stable: boolean) => {
    if (!stable) return;
    const height = app?.viewportStableHeight ?? 0;
    if (height < 80) return;
    if (full === 0 || height >= full - 24) {
      full = height;
      document.documentElement.style.setProperty("--app-height", `${height}px`);
    }
  };
  let baseline = 0;
  const shift = () => {
    const viewport = window.visualViewport;
    if (!viewport) return;
    const cover = Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop);
    const active = document.activeElement;
    const typing = active instanceof HTMLInputElement || active instanceof HTMLTextAreaElement;
    if (!typing) baseline = cover;
    const extra = typing ? Math.max(0, cover - baseline) : 0;
    document.documentElement.style.setProperty("--keyboard-shift", `${extra}px`);
    document.documentElement.classList.toggle("kb", extra > 80);
  };
  apply(true);
  shift();
  window.visualViewport?.addEventListener("resize", shift);
  window.visualViewport?.addEventListener("scroll", shift);
  if (!app?.onEvent || !app.offEvent) {
    return () => {
      window.visualViewport?.removeEventListener("resize", shift);
      window.visualViewport?.removeEventListener("scroll", shift);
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
    window.visualViewport?.removeEventListener("resize", shift);
    window.visualViewport?.removeEventListener("scroll", shift);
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