import type { Door, Me } from "../api";
import { BookCover } from "../BookCover";

export function ConfirmStep({
  preview,
  classTitle,
  portraitUrl,
  childName,
  childAge,
  door,
  whoTitle,
  sceneTitle,
  styleTitle,
  registerLabel,
  me,
  problem,
  ownTheme,
  creditsLeft,
  paymentsEnabled,
  offlineCatalog,
}: {
  preview?: string;
  classTitle: string;
  portraitUrl: string | null;
  childName: string;
  childAge: string;
  door: Door | null;
  whoTitle?: string;
  sceneTitle?: string;
  styleTitle?: string;
  registerLabel: string;
  me: Me | null;
  problem: string;
  ownTheme?: boolean;
  creditsLeft: boolean;
  paymentsEnabled: boolean;
  offlineCatalog: boolean;
}) {
  return (
    <div className="confirm">
      <BookCover image={preview} title={classTitle} photo={portraitUrl} />
      <ul className="facts">
        {me?.gift_available && (
          <li><span>Заказ</span><strong>Подарочная мини-книга</strong></li>
        )}
        <li>
          <span>Имя</span>
          <strong>
            {childName.trim()}
            {childAge ? `, ${childAge}` : ""}
          </strong>
        </li>
        <li>
          <span>{ownTheme ? "Тема" : "Дверь"}</span>
          <strong>{ownTheme ? "Своя тема" : door?.title_ru}</strong>
        </li>
        {!ownTheme && (
          <li>
            <span>Ситуация</span>
            <strong>{classTitle}</strong>
          </li>
        )}
        {whoTitle && (
          <li>
            <span>О ком</span>
            <strong>{whoTitle}</strong>
          </li>
        )}
        {sceneTitle && (
          <li>
            <span>Сцена</span>
            <strong>{sceneTitle}</strong>
          </li>
        )}
        <li>
          <span>Стиль</span>
          <strong>{styleTitle}</strong>
        </li>
        {!ownTheme && (
          <li>
            <span>Мир</span>
            <strong>{registerLabel}</strong>
          </li>
        )}
        {paymentsEnabled && (
          <li>
            <span>Баланс</span>
            <strong>{me ? `${me.books_balance} кн.` : "—"}</strong>
          </li>
        )}
        {problem.trim() && (
          <li className="story">
            <span>{ownTheme ? "Текст" : "История"}</span>
            <strong>{problem.trim()}</strong>
          </li>
        )}
      </ul>
      {paymentsEnabled && !creditsLeft && (
        <p className="note">На балансе нет книг. Оплатите пакет в боте — и можно собрать эту историю.</p>
      )}
      {offlineCatalog && (
        <p className="note">Каталог открыт локально. Чтобы отправить заказ, нужен запущенный сервер.</p>
      )}
    </div>
  );
}
