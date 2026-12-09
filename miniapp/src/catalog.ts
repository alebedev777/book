import doors from "../../shared/doors.json";
import type { Door, Style } from "./api";

export const FALLBACK_STYLES: Style[] = [
  { id: "disney", title_ru: "Дисней" },
  { id: "anime", title_ru: "Аниме" },
  { id: "watercolor", title_ru: "Акварель" },
  { id: "flat_graphic", title_ru: "Плоская графика" },
  { id: "storybook_ink", title_ru: "Книжная гравюра" },
];

export const STYLE_FACE: Record<string, { mood: string; line: string }> = {
  disney: {
    mood: "Мультфильм",
    line: "Тёплый объёмный мир, как в большом кино",
  },
  anime: {
    mood: "Аниме",
    line: "Живописное лето, мягкий свет и природа",
  },
  watercolor: {
    mood: "Акварель",
    line: "Воздушные краски и нежные размытые края",
  },
  flat_graphic: {
    mood: "Графика",
    line: "Ясные формы и спокойный плакат",
  },
  storybook_ink: {
    mood: "Гравюра",
    line: "Старинный штрих, лес и тайна",
  },
};

export function styleFace(id: string): { mood: string; line: string } {
  return STYLE_FACE[id] ?? { mood: "Стиль", line: "Иллюстрации в этом характере" };
}

export const LOCAL_DOORS = doors as Door[];

export const DOOR_FACE: Record<string, { tint: string }> = {
  home: { tint: "#f4e2cc" },
  peers: { tint: "#dcece4" },
  family: { tint: "#f8e8c8" },
  feeling: { tint: "#f8d8d0" },
  hard: { tint: "#e6e1f3" },
  own: { tint: "#efe4d4" },
};

export function doorFace(id: string): { tint: string } {
  return DOOR_FACE[id] ?? { tint: "#f3e6d4" };
}
