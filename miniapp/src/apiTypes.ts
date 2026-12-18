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
  gift_available?: boolean;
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
  bonus_books: number;
  invited: Invitee[];
};

export type ThemeChatMessage = { role: "user" | "assistant"; content: string };
