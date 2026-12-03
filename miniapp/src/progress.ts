import type { Order, OrderStatus } from "./api";

export const PHASES = [
  { id: "text", label: "Пишем сказку" },
  { id: "images", label: "Рисуем иллюстрации" },
  { id: "pdf", label: "Собираем книгу" },
] as const;

export function phaseState(status: Order["status"], id: (typeof PHASES)[number]["id"]): "done" | "now" | "todo" {
  const rank: Record<OrderStatus, number> = {
    pending: 0,
    generating_text: 0,
    generating_images: 1,
    building_pdf: 2,
    done: 3,
    failed: -1,
  };
  const index = id === "text" ? 0 : id === "images" ? 1 : 2;
  const current = rank[status];
  if (current < 0) return "todo";
  if (current > index) return "done";
  if (current === index) return "now";
  return "todo";
}

export function statusLabel(status: Order["status"]): string {
  const map: Record<OrderStatus, string> = {
    pending: "В очереди",
    generating_text: "Пишем сказку",
    generating_images: "Рисуем иллюстрации",
    building_pdf: "Собираем PDF",
    done: "Готово",
    failed: "Ошибка",
  };
  return map[status];
}
