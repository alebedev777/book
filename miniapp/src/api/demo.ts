import type { BookCard, Character, Me, Referrals } from "./api";

export function isDemo(): boolean {
  return new URLSearchParams(window.location.search).has("demo");
}

export const DEMO_ME: Me = {
  user: {
    telegram_user_id: 1,
    first_name: "Аня",
    username: "anya",
  },
  characters: [],
  books_balance: 2,
  books_purchased: 0,
  amount_paid_minor: 0,
  referral_code: "demo",
  referral_link: "https://t.me/bookbot?start=ref_demo",
  payments_enabled: false,
  locale: "ru",
  support_username: "telegram",
};

export const DEMO_BOOKS: BookCard[] = [
  { id: "demo-1", title: "Ночной сад", created_at: "2026-11-02T12:00:00Z" },
  { id: "demo-2", title: "Письмо дедушке", created_at: "2026-10-18T12:00:00Z" },
];

const DEMO_INVITED = [
  ["Маша", "masha"],
  ["Илья", "ilya"],
  ["Соня", "sonya"],
  ["Пётр", "peter"],
  ["Алина", "alina"],
  ["Кирилл", "kirill"],
  ["Даша", "dasha"],
  ["Никита", "nikita"],
  ["Лера", "lera"],
  ["Артём", "artem"],
  ["Оля", "olya"],
  ["Глеб", "gleb"],
  ["Вера", "vera"],
  ["Марк", "mark"],
  ["Катя", "kate"],
  ["Тимур", "timur"],
  ["Нина", "nina"],
  ["Лев", "lev"],
  ["Полина", "polina"],
  ["Егор", "egor"],
] as const;

export const DEMO_REFERRALS: Referrals = {
  count: DEMO_INVITED.length,
  bonus_books: 3,
  invited: DEMO_INVITED.map(([first_name, username]) => ({ first_name, username })),
};

const DEMO_STORAGE = "book-demo-profile-v1";

export function demoProfile(): Me {
  try {
    const saved = localStorage.getItem(DEMO_STORAGE);
    if (saved) return { ...DEMO_ME, characters: JSON.parse(saved) };
  } catch { /* Start with an empty local preview when storage is unavailable. */ }
  return { ...DEMO_ME, characters: [] };
}

export function saveDemoCharacter(character: Character): Character {
  const others = demoProfile().characters.filter((item) => item.id !== character.id);
  localStorage.setItem(DEMO_STORAGE, JSON.stringify([...others, character]));
  return character;
}

export function deleteDemoCharacter(id: string): void {
  localStorage.setItem(DEMO_STORAGE, JSON.stringify(demoProfile().characters.filter((item) => item.id !== id)));
}

export async function demoPhoto(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("Не удалось прочитать фото."));
    reader.readAsDataURL(blob);
  });
}
