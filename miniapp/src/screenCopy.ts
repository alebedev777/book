import type { OrderStatus } from "./api";
import type { Panel } from "./WizardChrome";
import { STEP_COPY, type Step } from "./wizard";

const PANEL_COPY = {
  books: { title: "Мои книги", lede: "Нажмите на книгу, чтобы получить PDF в чате." },
  profile: { title: "Профиль", lede: "" },
  subscription: { title: "Книга или подписка", lede: "" },
  suggest: { title: "Предложение", lede: "Напишите, что улучшить в приложении." },
} as const;

function booksAccusative(count: number): string {
  const mod10 = count % 10;
  const mod100 = count % 100;
  if (mod10 === 1 && mod100 !== 11) return "книгу";
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return "книги";
  return "книг";
}

export function referralLede(bonusBooks = 3): string {
  return `Отправьте ссылку другу, который ещё не открывал бота. Тестовые покупки не учитываются. После первой реальной оплаты на ваш баланс придёт ${bonusBooks} ${booksAccusative(bonusBooks)}.`;
}

export function screenCopy(input: {
  panel: Panel | null;
  step: Step;
  picking: boolean;
  orderStatus?: OrderStatus;
  factStands: boolean;
  referralBonus?: number;
}): { title: string; lede: string } {
  if (input.panel === "referrals") {
    return { title: "Приглашения", lede: referralLede(input.referralBonus) };
  }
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
