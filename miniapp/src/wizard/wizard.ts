import type { Character, Me } from "../api/api";
import type { BookSource } from "../api/orderForm";

// A direct transition is safe only when the parent has exactly one way to create a book.
export function bookChoices(me: Me, heroId: string): BookSource[] {
  const choices: BookSource[] = [];
  if (me.gift_available) choices.push("free");
  if (me.store?.singles.includes(heroId)) choices.push("single");
  if (me.books_balance > 0) choices.push("balance");
  return choices;
}

export function withCharacter(profile: Me, created: Character): Me {
  const characters = profile.characters.slice();
  const index = characters.findIndex(item => item.id === created.id);
  if (index < 0) characters.push(created);
  else characters[index] = created;
  return { ...profile, characters };
}

export function canEditHero(me: Me | null, id: string): boolean {
  const store = me?.store;
  return !store || store.singles.includes(id) || store.subscriptions.some(s => s.hero === id);
}

export type Step = "hero" | "shop" | "photo" | "child_profile" | "near_people" | "door" | "class" | "detail" | "own" | "style" | "confirm" | "wait";

export const OWN_DOOR = "own";
export const REGISTER_LABELS = { life: "Без волшебства", wonder: "Волшебство" } as const;
export type Register = keyof typeof REGISTER_LABELS;
export type Scene = "literal" | "image";

export const TELEGRAM_HINT =
  "Откройте приложение заново из чата с ботом в Telegram.";

export function bookFlow(needsPhoto: boolean, ownTheme: boolean, needsProfile = false, needsPeople = false, inlineDetail = false): Step[] {
  const afterDoor: Step[] = ownTheme ? ["own", "style", "confirm"] : ["class", ...(inlineDetail ? [] : ["detail" as const]), "style", "confirm"];
  const themes: Step[] = [...(needsProfile ? ["child_profile" as const] : []), ...(needsPeople ? ["near_people" as const] : []), "door", ...afterDoor];
  return needsPhoto ? ["hero", "photo", ...themes] : ["hero", ...themes];
}

export function progressSteps(
  flow: Step[],
  journey: Step[] | null,
  opts: { store?: boolean; showCreateForm: boolean; hasSaved: boolean; giftAvailable: boolean },
): Step[] {
  if (!opts.store) return [...flow];
  const route = journey ?? flow;
  const book = route.filter((s) => s !== "shop" && s !== "wait");
  if (opts.showCreateForm && book.includes("hero")) return [...book];
  const topic = book.filter((s) => s !== "hero" && s !== "photo");
  if (topic.length) return topic;
  if (!opts.showCreateForm || (!opts.hasSaved && opts.giftAvailable)) return ["door", "style", "confirm"];
  return [];
}

export const SCENES: { id: Scene; title: string }[] = [
  { id: "literal", title: "Как в жизни ребёнка" },
  { id: "image", title: "Через зверя или предмет" },
];

export const STEP_COPY: Record<Exclude<Step, "wait">, { title: string; lede: string }> = {
  hero: { title: "Как зовут ребёнка?", lede: "Так мы будем называть героя книги." },
  shop: { title: "Книги и подписка", lede: "" },
  child_profile: { title: "Расскажите о ребёнке", lede: "Можно ответить выборочно и дополнить анкету позже." },
  near_people: { title: "Кто рядом?", lede: "Близкие и питомцы могут появляться в сказках. Добавьте сейчас или позже." },
  photo: { title: "Фото ребёнка", lede: "По нему мы нарисуем героя." },
  door: { title: "О чём сказка?", lede: "Выберите тему или предложите свою." },
  class: { title: "Выберите историю", lede: "Выберите историю или предложите свою." },
  detail: { title: "Что произошло?", lede: "Расскажите о случае из жизни ребёнка." },
  own: { title: "Своя история", lede: "" },
  style: { title: "Стиль иллюстраций", lede: "Выберите рисунок, который понравится ребёнку." },
  confirm: { title: "Проверьте детали", lede: "" },
};

export function explain(error: unknown): string {
  const message = error instanceof Error ? error.message : "";
  if (/failed to fetch|networkerror|load failed|timeout/i.test(message)) {
    return "Не удалось подключиться. Проверьте интернет и попробуйте снова.";
  }
  if (/init data|unauthorized/i.test(message)) return TELEGRAM_HINT;
  const messages: Record<string, string> = {
    books: "Не удалось загрузить книги.",
    send_failed: "Не удалось отправить PDF. Попробуйте ещё раз.",
    invalid_image_type: "Выберите фото в формате JPG или PNG.",
    file_too_large: "Фото слишком большое. Выберите файл поменьше.",
    consent_required: "Подтвердите согласие на обработку фото.",
    theme_dialog_failed: "Не удалось получить ответ. Отправьте сообщение ещё раз.",
    feedback_failed: "Не удалось отправить сообщение. Попробуйте ещё раз.",
    blob: "Не удалось открыть фото. Выберите другой снимок.",
  };
  if (Object.hasOwn(messages, message)) return messages[message];
  if (/^[А-ЯЁ][^<>\n]{1,180}$/u.test(message)) return message;
  return "Что-то пошло не так. Попробуйте ещё раз.";
}

/** Самый новый готовый портрет. API отдаёт looks от нового к старому, updated_at это подтверждает. */
export function latestReadyLook(character: Character) {
  const ready = character.looks.filter((look) => look.status === "ready" && look.image_url);
  ready.sort((a, b) => Date.parse(b.updated_at || "") - Date.parse(a.updated_at || ""));
  return ready[0] ?? null;
}

/** Обложка героя: последняя генерация, иначе живое фото. */
export function coverPortraitUrl(
  character: Character | null,
  photoUrl: string | null,
  creating: boolean,
): string | null {
  if (creating && photoUrl) return photoUrl;
  if (!character) return photoUrl;
  return latestReadyLook(character)?.image_url ?? photoUrl ?? character.photo_url ?? null;
}

export async function compressImage(file: File, maxSide = 1280): Promise<Blob> {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
  const w = Math.round(bitmap.width * scale);
  const h = Math.round(bitmap.height * scale);
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  if (!ctx) return file;
  ctx.drawImage(bitmap, 0, 0, w, h);
  return new Promise((resolve, reject) => {
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("blob"))), "image/jpeg", 0.85);
  });
}
