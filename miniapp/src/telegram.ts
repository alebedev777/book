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

function typingNow(): boolean {
  const active = document.activeElement;
  return active instanceof HTMLInputElement || active instanceof HTMLTextAreaElement;
}

function stableHeight(): number {
  const telegram = window.Telegram?.WebApp?.viewportStableHeight ?? 0;
  return telegram >= 80 ? Math.round(telegram) : Math.round(window.innerHeight);
}

function layoutSize(): { height: number; offsetTop: number } {
  const viewport = window.visualViewport;
  if (viewport && viewport.height >= 80) {
    return { height: Math.round(viewport.height), offsetTop: Math.round(viewport.offsetTop) };
  }
  return { height: stableHeight(), offsetTop: 0 };
}

function applyLayout(): void {
  const { height, offsetTop } = layoutSize();
  const root = document.documentElement;
  if (height >= 80) {
    root.style.setProperty("--app-height", `${height}px`);
  }
  root.style.setProperty("--viewport-offset", `${offsetTop}px`);
  const typing = typingNow();
  if (typing && height < stableHeight() - 48) {
    root.dataset.keyboard = "open";
  } else if (!typing) {
    root.removeAttribute("data-keyboard");
  }
}

export function bindViewport(): () => void {
  const app = window.Telegram?.WebApp;
  applyChromeTop();
  let revealTimer = 0;
  const onViewport = () => applyLayout();
  const onFocusIn = (event: FocusEvent) => {
    const target = event.target;
    if (target instanceof HTMLTextAreaElement) {
      applyLayout();
      return;
    }
    if (!(target instanceof HTMLInputElement)) return;
    if (target.type === "checkbox" || target.type === "file" || target.type === "radio") return;
    applyLayout();
  };
  const onFocusOut = () => {
    window.clearTimeout(revealTimer);
    revealTimer = window.setTimeout(() => {
      if (typingNow()) return;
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

export function openTelegramLink(url: string): void {
  const app = window.Telegram?.WebApp;
  if (app?.openTelegramLink) {
    app.openTelegramLink(url);
    return;
  }
  window.open(url, "_blank", "noopener");
}