import type { Door, Style } from "./api";
import { SCENES, type Register, type Scene } from "./wizard";

export function storySelection(input: {
  doors: Door[];
  styles: Style[];
  doorId: string | null;
  classId: string | null;
  whoId: string | null;
  whoCustom: string;
  sceneId: Scene | null;
  sceneCustom: string;
  styleId: string | null;
  own: boolean;
  register: Register;
}) {
  const door = input.doors.find((item) => item.id === input.doorId) ?? null;
  const storyClass = door?.classes.find((item) => item.id === input.classId) ?? null;
  const whoOwn = input.whoCustom.trim();
  const sceneOwn = input.sceneCustom.trim();
  return {
    door,
    storyClass,
    whoOwn,
    sceneOwn,
    classTitle: input.own ? "Своя история" : (storyClass?.title_ru ?? ""),
    whoTitle: whoOwn || storyClass?.who.find((item) => item.id === input.whoId)?.title_ru,
    sceneTitle: sceneOwn || SCENES.find((item) => item.id === input.sceneId)?.title,
    styleTitle: input.styles.find((style) => style.id === input.styleId)?.title_ru,
    registerLabel: input.register === "wonder" ? "Волшебство" : "Как в жизни",
    canClassNext:
      storyClass !== null &&
      (storyClass.who.length === 0 || input.whoId !== null || whoOwn.length >= 2) &&
      (!storyClass.ask_scene || input.sceneId !== null || sceneOwn.length >= 2),
  };
}

export function canMove(input: {
  step: string;
  canHeroNext: boolean;
  canPhotoNext: boolean;
  canDoorNext: boolean;
  canClassNext: boolean;
  canDetailNext: boolean;
  canOwnNext: boolean;
  canStyleNext: boolean;
  creditsLeft: boolean;
}): boolean {
  if (input.step === "hero") return input.canHeroNext;
  if (input.step === "photo") return input.canPhotoNext;
  if (input.step === "door") return input.canDoorNext;
  if (input.step === "class") return input.canClassNext;
  if (input.step === "detail") return input.canDetailNext;
  if (input.step === "own") return input.canOwnNext;
  if (input.step === "style") return input.canStyleNext;
  if (input.step === "confirm") return input.creditsLeft;
  return false;
}
