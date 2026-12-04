import type { BookCard, Me, Referrals } from "./api";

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

export const DEMO_REFERRALS: Referrals = {
  count: 2,
  invited: [
    { first_name: "Маша", paid: true },
    { first_name: "Илья", paid: false },
  ],
};
