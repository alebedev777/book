import { countForm } from "../lib/counts";
import type { OrderStatus } from "../api/api";
import type { Panel } from "../ui/WizardChrome";
import { STEP_COPY, type Step } from "./wizard";

const PANEL_COPY = {
  books: { title: "Мои книги", lede: "Нажмите на книгу, чтобы получить PDF в чате." },
  profile: { title: "Профиль", lede: "" },
  subscription: { title: "Книга или подписка", lede: "" },
  suggest: { title: "Предложение", lede: "Напишите, что улучшить в приложении." },
} as const;

export function referralLede(bonusBooks = 3): string {
  return `Отправьте ссылку другу, который ещё не открывал бота. Тестовые покупки не учитываются. После первой реальной оплаты на ваш баланс придёт ${bonusBooks} ${countForm(bonusBooks, "книгу", "книги", "книг")}.`;
}

export function screenCopy(input: {
  panel: Panel | null;
  step: Step;
  picking: boolean;
  orderStatus?: OrderStatus;
  factStands: boolean;
  referralBonus?: number;
  printBook?: boolean;
  hasStore?: boolean;
  plan?: "single" | "subscription" | null;
  bookProduct?: string;
  packTitle?: string;
  addingHero?: boolean;
  editor?: boolean;
  classFactHint?: string;
  classFactLine?: string;
  doorTitle?: string;
  childName?: string;
}): { title: string; lede: string } {
  if (input.panel === "books" && input.printBook && input.hasStore) {
    return { title: "Печать книги", lede: "Заполните заявку для расчёта стоимости." };
  }
  if ((input.panel === "subscription" || (!input.panel && input.step === "shop")) && input.plan && !input.addingHero) {
    return { title: input.plan === "single" ? (input.packTitle ?? "Книга") : "Подписка на месяц", lede: "" };
  }
  if (!input.panel && input.editor) {
    return { title: "Изменить героя", lede: "Изменения попадут в следующие книги." };
  }
  if (input.panel === "referrals") {
    return { title: "Приглашения", lede: referralLede(input.referralBonus) };
  }
  if (input.panel) return PANEL_COPY[input.panel];
  if (input.step === "class" && input.factStands && input.classFactHint) {
    return { title: input.classFactHint, lede: input.classFactLine ?? "" };
  }
  if (input.step === "class" && input.doorTitle) {
    return { ...STEP_COPY.class, title: input.doorTitle };
  }
  if (input.step === "child_profile") {
    return { ...STEP_COPY.child_profile, title: `Ваш герой — ${input.childName ?? ""}` };
  }
  if (input.step === "near_people") {
    return { ...STEP_COPY.near_people, title: "Рядом с ребёнком" };
  }
  if (input.step === "wait") {
    if (input.orderStatus === "failed") {
      return { title: "Не удалось создать книгу", lede: "Текст и стиль сохранены до закрытия приложения. Перед повтором проверим заказ и баланс." };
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
