import { DEMO_BOOKS, DEMO_REFERRALS, isDemo, demoProfile, saveDemoCharacter, deleteDemoCharacter, demoPhoto } from "./demo";
import type { BookSource } from "./orderForm";
import type {
  BookCard,
  Character,
  Door,
  Me,
  Order,
  OrderStatus,
  Referrals,
  Style,
  ThemeChatMessage,
} from "./apiTypes";

export type {
  BookCard,
  Character,
  CharacterLook,
  Door,
  Invitee,
  LookStatus,
  Me,
  MeUser,
  Order,
  OrderStatus,
  Referrals,
  StoryClass,
  Style,
  Theme,
  ThemeChatMessage,
  WhoOption,
} from "./apiTypes";

const fromEnv = import.meta.env.VITE_API_URL;
export const API = fromEnv === undefined ? "http://localhost:8000" : fromEnv;

export async function fetchMe(initData: string): Promise<Me> {
  if (isDemo()) return demoProfile();
  const q = new URLSearchParams({ init_data: initData });
  const r = await fetch(`${API}/api/me?${q}`);
  if (!r.ok) throw new Error("profile");
  return r.json();
}

export async function createCharacter(form: FormData): Promise<Character> {
  if (isDemo()) {
    const age = Number(form.get("child_age"));
    const photo = form.get("photo");
    return saveDemoCharacter({
      id: crypto.randomUUID(),
      name: String(form.get("child_name") || "Герой"),
      age: Number.isFinite(age) && age > 0 ? age : null,
      photo_url: photo instanceof Blob ? await demoPhoto(photo) : "",
      looks: [],
    });
  }
  const r = await fetch(`${API}/api/characters`, { method: "POST", body: form });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "character_failed");
  }
  return r.json();
}

export async function updateCharacter(id: string, form: FormData): Promise<Character> {
  if (isDemo()) {
    const character = demoProfile().characters.find((item) => item.id === id);
    if (!character) throw new Error("Ребёнок не найден.");
    const photo = form.get("photo");
    return saveDemoCharacter({ ...character, name: String(form.get("child_name")), age: Number(form.get("child_age")),
      photo_url: photo instanceof Blob ? await demoPhoto(photo) : character.photo_url,
      looks: photo instanceof Blob ? [] : character.looks });
  }
  const r = await fetch(`${API}/api/characters/${id}`, { method: "PATCH", body: form });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "character_failed");
  }
  return r.json();
}

export async function deleteCharacter(id: string, initData: string): Promise<void> {
  if (isDemo()) return deleteDemoCharacter(id);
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

const THEME_FALLBACKS = [
  "Кто в этой истории рядом с ребёнком?",
  "Какая знакомая ребёнку деталь пригодится в этой сцене?",
  "Какой момент вам хочется прочитать вместе в конце?",
];

export async function replyTheme(initData: string, messages: ThemeChatMessage[], source: BookSource): Promise<string> {
  const said = messages.filter((item) => item.role === "user").length;
  if (isDemo()) return THEME_FALLBACKS[Math.min(said - 1, THEME_FALLBACKS.length - 1)] ?? THEME_FALLBACKS[0];
  const form = new FormData();
  form.append("init_data", initData);
  form.append("messages", JSON.stringify(messages));
  form.append("source", source);
  const r = await fetch(`${API}/api/theme-dialog`, { method: "POST", body: form });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "theme_dialog_failed");
  }
  const data = (await r.json()) as { reply?: string };
  return (data.reply || "").trim();
}

export async function openSupport(initData: string): Promise<void> {
  if (isDemo()) return;
  const form = new FormData();
  form.append("init_data", initData);
  const r = await fetch(`${API}/api/support`, { method: "POST", body: form });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    const detail = typeof body.detail === "string" ? body.detail : "";
    throw new Error(detail || "Поддержка сейчас недоступна. Попробуйте ещё раз.");
  }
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
