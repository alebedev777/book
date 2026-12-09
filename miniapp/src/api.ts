import { DEMO_BOOKS, DEMO_REFERRALS, isDemo } from "./demo";

const fromEnv = import.meta.env.VITE_API_URL;
const API = fromEnv === undefined ? "http://localhost:8000" : fromEnv;

export type Theme = {
  id: string;
  title_ru: string;
  learning_goal: string;
  age_range: string;
};

export type WhoOption = { id: string; title_ru: string };

export type StoryClass = {
  id: string;
  title_ru: string;
  line: string;
  hint: string;
  promise: string;
  age_range: string;
  weight: "ordinary" | "careful" | "adult";
  fact_stands: boolean;
  ask_scene: boolean;
  who: WhoOption[];
};

export type Door = {
  id: string;
  title_ru: string;
  line: string;
  classes: StoryClass[];
};

export type Style = { id: string; title_ru: string };

export type OrderStatus =
  | "pending"
  | "generating_text"
  | "generating_images"
  | "building_pdf"
  | "done"
  | "failed";

export type Order = {
  id: string;
  status: OrderStatus;
  progress_percent: number;
  page_count?: number;
  preview_urls?: string[];
  pdf_url?: string;
  error_message?: string;
};

export type LookStatus = "pending" | "ready" | "failed";

export type CharacterLook = {
  style_id: string;
  title_ru: string;
  status: LookStatus;
  image_url?: string | null;
  updated_at?: string | null;
};

export type Character = {
  id: string;
  name: string;
  age?: number | null;
  photo_url: string;
  looks: CharacterLook[];
};

export type MeUser = {
  telegram_user_id: number;
  first_name: string;
  last_name?: string | null;
  username?: string | null;
  photo_url?: string | null;
};

export type Me = {
  user: MeUser;
  characters: Character[];
  books_balance: number;
  books_purchased: number;
  amount_paid_minor: number;
  referral_code: string;
  referral_link?: string | null;
  payments_enabled: boolean;
  locale?: string;
  support_username?: string | null;
};

export type BookCard = {
  id: string;
  title: string;
  cover_url?: string | null;
  created_at: string;
};

export type Invitee = {
  first_name: string;
  username?: string | null;
  photo_url?: string | null;
};

export type Referrals = {
  count: number;
  invited: Invitee[];
};

export async function fetchMe(initData: string): Promise<Me> {
  const q = new URLSearchParams({ init_data: initData });
  const r = await fetch(`${API}/api/me?${q}`);
  if (!r.ok) throw new Error("profile");
  return r.json();
}

export async function createCharacter(form: FormData): Promise<Character> {
  if (isDemo()) {
    const age = Number(form.get("child_age"));
    return {
      id: "demo-hero",
      name: String(form.get("child_name") || "Герой"),
      age: Number.isFinite(age) && age > 0 ? age : null,
      photo_url: "",
      looks: [],
    };
  }
  const r = await fetch(`${API}/api/characters`, { method: "POST", body: form });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "character_failed");
  }
  return r.json();
}

export async function updateCharacter(id: string, form: FormData): Promise<Character> {
  const r = await fetch(`${API}/api/characters/${id}`, { method: "PATCH", body: form });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "character_failed");
  }
  return r.json();
}

export async function deleteCharacter(id: string, initData: string): Promise<void> {
  const q = new URLSearchParams({ init_data: initData });
  const r = await fetch(`${API}/api/characters/${id}?${q}`, { method: "DELETE" });
  if (!r.ok && r.status !== 204) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "character_failed");
  }
}

export async function fetchDoors(): Promise<Door[]> {
  const r = await fetch(`${API}/api/doors`);
  if (!r.ok) throw new Error("doors");
  return r.json();
}

export async function fetchStyles(): Promise<Style[]> {
  const r = await fetch(`${API}/api/styles`);
  if (!r.ok) throw new Error("styles");
  return r.json();
}

export async function createOrder(form: FormData): Promise<{ id: string; status: OrderStatus }> {
  if (isDemo()) return { id: "demo-order", status: "done" };
  const r = await fetch(`${API}/api/orders`, { method: "POST", body: form });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "order_failed");
  }
  return r.json();
}

export async function getOrder(id: string, initData: string): Promise<Order> {
  if (isDemo()) return { id, status: "done", progress_percent: 100, page_count: 8 };
  const q = new URLSearchParams({ init_data: initData });
  const r = await fetch(`${API}/api/orders/${id}?${q}`);
  if (!r.ok) throw new Error("order_status");
  return r.json();
}

export async function fetchBooks(initData: string): Promise<BookCard[]> {
  if (isDemo()) return DEMO_BOOKS;
  const q = new URLSearchParams({ init_data: initData });
  const r = await fetch(`${API}/api/books?${q}`);
  if (!r.ok) throw new Error("books");
  return r.json();
}

export async function sendBook(id: string, initData: string): Promise<void> {
  if (isDemo()) return;
  const form = new FormData();
  form.append("init_data", initData);
  const r = await fetch(`${API}/api/orders/${id}/send`, { method: "POST", body: form });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "send_failed");
  }
}

export async function fetchReferrals(initData: string): Promise<Referrals> {
  if (isDemo()) return DEMO_REFERRALS;
  const q = new URLSearchParams({ init_data: initData });
  const r = await fetch(`${API}/api/referrals?${q}`);
  if (!r.ok) throw new Error("referrals");
  return r.json();
}

export type ThemeChatMessage = { role: "user" | "assistant"; content: string };

const THEME_FALLBACKS = [
  "Кто в этой истории рядом с ребёнком?",
  "Что должно остаться правдой, без другого конца?",
  "Можно оставить в конце одну вещь из этого дня в руках у ребёнка.",
];

export async function replyTheme(initData: string, messages: ThemeChatMessage[]): Promise<string> {
  const said = messages.filter((item) => item.role === "user").length;
  if (isDemo()) return THEME_FALLBACKS[Math.min(said - 1, THEME_FALLBACKS.length - 1)] ?? THEME_FALLBACKS[0];
  const r = await fetch(`${API}/api/theme-dialog`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ init_data: initData, messages }),
  });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "theme_dialog_failed");
  }
  const data = (await r.json()) as { reply?: string };
  return (data.reply || "").trim();
}

export async function sendSuggestion(initData: string, text: string, voice?: Blob | null): Promise<void> {
  if (isDemo()) return;
  const form = new FormData();
  form.append("init_data", initData);
  form.append("text", text);
  if (voice && voice.size > 0) {
    const ext = voice.type.includes("mp4") ? "m4a" : voice.type.includes("ogg") ? "ogg" : "webm";
    form.append("voice", voice, `suggestion.${ext}`);
  }
  const r = await fetch(`${API}/api/feedback`, { method: "POST", body: form });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "feedback_failed");
  }
}