import type { Order, OrderStatus } from "../api/api";

export const PHASES = [
  { id: "text", label: "Пишем историю" },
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
  if (status === "pending" || current < 0) return "todo";
  if (current > index) return "done";
  if (current === index) return "now";
  return "todo";
}
