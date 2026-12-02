export type TelegramUser = {
  id: number;
  first_name?: string;
  last_name?: string;
  username?: string;
  photo_url?: string;
};

const DEV_USER = {
  id: 900001,
  first_name: "Dev",
  last_name: "User",
  username: "devuser",
};

function devInitData(): string {
  const user = encodeURIComponent(JSON.stringify(DEV_USER));
  const authDate = Math.floor(Date.now() / 1000);
  return `user=${user}&auth_date=${authDate}&hash=dev-local-preview`;
}

export function getInitData(): string {
  const tg = window.Telegram?.WebApp;
  if (tg?.initData) return tg.initData;
  if (import.meta.env.DEV) return import.meta.env.VITE_DEV_INIT_DATA || devInitData();
  return import.meta.env.VITE_DEV_INIT_DATA || "";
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
}