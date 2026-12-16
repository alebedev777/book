import type { OrderStatus } from "./api";
import type { Panel } from "./WizardChrome";
import { STEP_COPY, type Step } from "./wizard";

const PANEL_COPY = {
  books: { title: "Мои книги", lede: "Нажмите на книгу, чтобы получить PDF в чате." },
  referrals: { title: "Приглашения", lede: "Поделитесь ссылкой с друзьями." },
  profile: { title: "Профиль", lede: "" },
  suggest: { title: "Предложение", lede: "Напишите, что улучшить в приложении." },
} as const;

export function screenCopy(input: {
  panel: Panel | null;
  step: Step;
  picking: boolean;
  orderStatus?: OrderStatus;
  factStands: boolean;
}): { title: string; lede: string } {
  if (input.panel) return PANEL_COPY[input.panel];
  if (input.step === "wait") {
    if (input.orderStatus === "failed") {
      return { title: "Не удалось создать книгу", lede: "Попробуйте ещё раз или напишите в поддержку." };
    }
    return input.orderStatus === "done"
      ? {
          title: "Книга готова",
          lede: "Приятного чтения!",
        }
      : {
          title: "Создаём книгу",
          lede: "Можно закрыть приложение. PDF пришлём в Telegram.",
        };
  }
  if (input.picking) {
    return { title: "Кто будет героем?", lede: "" };
  }
  if (input.step === "detail" && input.factStands) {
    return {
      title: STEP_COPY.detail.title,
      lede: "Напишите об этом в двух словах. Подробности можно опустить.",
    };
  }
  return STEP_COPY[input.step];
}