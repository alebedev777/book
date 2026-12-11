import type { Panel } from "./WizardChrome";
import { STEP_COPY, type Step } from "./wizard";

const PANEL_COPY = {
  books: { title: "Мои книги", lede: "Нажмите книгу — PDF придёт в чат." },
  referrals: { title: "Приглашения", lede: "Кого вы позвали, и ссылка, которой можно делиться." },
  profile: { title: "Профиль", lede: "Книги, поддержка и ваши идеи." },
  suggest: { title: "Предложение", lede: "Напишите, что улучшить в приложении." },
} as const;

export function screenCopy(input: {
  panel: Panel | null;
  step: Step;
  picking: boolean;
  orderDone: boolean;
  factStands: boolean;
}): { title: string; lede: string } {
  if (input.panel) return PANEL_COPY[input.panel];
  if (input.step === "wait") {
    return input.orderDone
      ? {
          title: "Книга готова",
          lede: "Страницы можно посмотреть здесь, PDF также придёт в чат с ботом.",
        }
      : {
          title: "Книга собирается",
          lede: "Можно закрыть приложение — готовый PDF придёт в чат с ботом.",
        };
  }
  if (input.picking) {
    return { title: "Кто в книге?", lede: "Выберите готового героя или добавьте другого ребёнка." };
  }
  if (input.step === "detail" && input.factStands) {
    return {
      title: STEP_COPY.detail.title,
      lede: "Можно ничего не писать. Волшебство в этой истории не отменяет то, что случилось.",
    };
  }
  return STEP_COPY[input.step];
}