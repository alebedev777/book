import doors from "../../../shared/doors.json";
import type { Door, Style } from "./api";
import { isRecord } from "./http";

export const FALLBACK_STYLES: Style[] = [
  { id: "disney", title_ru: "Дисней" },
  { id: "anime", title_ru: "Аниме" },
  { id: "watercolor", title_ru: "Акварель" },
  { id: "flat_graphic", title_ru: "Плоская графика" },
  { id: "storybook_ink", title_ru: "Книжная гравюра" },
];

export const STYLE_LINES: Record<string, string> = {
  disney: "Объёмные персонажи и тёплые цвета",
  anime: "Мягкий свет и выразительные лица",
  watercolor: "Прозрачные краски и плавные переходы",
  flat_graphic: "Чёткие силуэты и яркие цвета",
  storybook_ink: "Тонкие штрихи и множество деталей",
};

function isDoor(value: unknown): value is Door {
  return isRecord(value) && typeof value.id === "string" && typeof value.title_ru === "string" && Array.isArray(value.classes);
}

const catalog: unknown = doors;
export const LOCAL_DOORS: Door[] = Array.isArray(catalog) ? catalog.filter(isDoor) : [];

export const DOOR_FACE: Record<string, { tint: string }> = {
  adventure: { tint: "#dfebf7" },
  school: { tint: "#e5e9d8" },
  home: { tint: "#f4e2cc" },
  peers: { tint: "#dcece4" },
  family: { tint: "#f8e8c8" },
  hard: { tint: "#e6e1f3" },
  own: { tint: "#efe4d4" },
};

export function doorFace(id: string): { tint: string } {
  return DOOR_FACE[id] ?? { tint: "#f3e6d4" };
}
