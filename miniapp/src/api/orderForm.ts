import { OWN_DOOR } from "../wizard/wizard";

export type BookSource = "single" | "balance" | "free";

export function orderForm(input: {
  source: BookSource;
  requestId: string;
  initData: string;
  characterId: string;
  styleId: string;
  own: boolean;
  ownTheme: string;
  doorId: string | null;
  classId: string | null;
  who: string;
  scene: string;
  problem: string;
  register: string;
}): FormData {
  const form = new FormData();
  form.append("init_data", input.initData);
  form.append("character_id", input.characterId);
  form.append("source", input.source);
  form.append("request_id", input.requestId);
  form.append("style_id", input.styleId);
  form.append("story_register", input.register);
  if (input.own) {
    form.append("door_id", OWN_DOOR);
    form.append("custom_theme", input.ownTheme.trim());
    form.append("story_problem", input.ownTheme.trim());
    return form;
  }
  if (input.doorId) form.append("door_id", input.doorId);
  if (input.classId) form.append("theme_id", input.classId);
  if (input.who) form.append("story_who", input.who);
  if (input.scene) form.append("story_scene", input.scene);
  if (input.problem.trim()) form.append("story_problem", input.problem.trim());
  return form;
}
