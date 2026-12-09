import type { Character } from "./api";

export type Step = "hero" | "photo" | "door" | "class" | "detail" | "own" | "style" | "confirm" | "wait";

export const OWN_DOOR = "own";
export type Register = "life" | "wonder";
export type Scene = "literal" | "image";

export const TELEGRAM_HINT =
  "Откройте приложение из Telegram или задайте VITE_DEV_INIT_DATA для разработки.";

export function bookFlow(needsPhoto: boolean, ownTheme: boolean): Step[] {
  const afterDoor: Step[] = ownTheme ? ["own", "style", "confirm"] : ["class", "detail", "style", "confirm"];
  const themes: Step[] = ["door", ...afterDoor];
  return needsPhoto ? ["hero", "photo", ...themes] : ["hero", ...themes];
}

export const SCENES: { id: Scene; title: string }[] = [
  { id: "literal", title: "Как в жизни ребёнка" },
  { id: "image", title: "Через зверя или предмет" },
];

export const STEP_COPY: Record<Exclude<Step, "wait">, { title: string; lede: string }> = {
  hero: {
    title: "Кто герой?",
    lede: "Имя прозвучит в сказке.",
  },
  photo: {
    title: "Фото ребёнка",
    lede: "Так герой будет похож.",
  },
  door: {
    title: "О чём поговорим?",
    lede: "Выберите, что сейчас важно дома. Книга возьмёт одну историю.",
  },
  class: {
    title: "Что именно?",
    lede: "Одна ситуация. Сверху неё книга не добавит другую беду.",
  },
  detail: {
    title: "Как расскажем?",
    lede: "Можно ничего не писать. Если напишете, сказка пойдёт от ваших слов.",
  },
  own: {
    title: "Своя тема",
    lede: "Можно отвечать в чате. «Дальше» заберёт в книгу всё, что вы написали.",
  },
  style: {
    title: "В каком мире?",
    lede: "Листайте. В центре каждого мира стоит ребёнок — в книге на его месте будет ваш.",
  },
  confirm: {
    title: "Вот книга",
    lede: "Проверьте, о чём она. Если что-то не то — вернитесь на шаг назад.",
  },
};

export function explain(error: unknown): string {
  if (error instanceof Error) {
    if (error.message === "Failed to fetch" || error.message.includes("NetworkError")) {
      return "Не получилось связаться с сервером. Запустите API и попробуйте ещё раз.";
    }
    return error.message;
  }
  return "Ошибка заказа";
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

export function weightMark(weight: "ordinary" | "careful" | "adult"): string | null {
  if (weight === "careful") return "Бережно";
  if (weight === "adult") return "Прямо и тихо";
  return null;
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
