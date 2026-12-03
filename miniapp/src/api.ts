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
};

export async function fetchMe(initData: string): Promise<Me> {
  const q = new URLSearchParams({ init_data: initData });
  const r = await fetch(`${API}/api/me?${q}`);
  if (!r.ok) throw new Error("profile");
  return r.json();
}

export async function createCharacter(form: FormData): Promise<Character> {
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
  const r = await fetch(`${API}/api/orders`, { method: "POST", body: form });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || "order_failed");
  }
  return r.json();
}

export async function getOrder(id: string, initData: string): Promise<Order> {
  const q = new URLSearchParams({ init_data: initData });
  const r = await fetch(`${API}/api/orders/${id}?${q}`);
  if (!r.ok) throw new Error("order_status");
  return r.json();
}