import { BookCover } from "../ui/BookCover";
import type { BookSource } from "../api/orderForm";

export function ConfirmStep({
  preview,
  classTitle,
  portraitUrl,
  childName,
  childAge,
  whoTitle,
  sceneTitle,
  styleTitle,
  registerLabel,
  source,
  premise,
  detailQuestion,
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
  whoTitle?: string;
  sceneTitle?: string;
  styleTitle?: string;
  registerLabel: string;
  source: BookSource;
  premise?: string;
  detailQuestion?: string;
  problem: string;
  ownTheme?: boolean;
  creditsLeft: boolean;
  paymentsEnabled: boolean;
  offlineCatalog: boolean;
}) {
  const age = Number(childAge);
  const years = age === 1 ? "год" : age >= 2 && age <= 4 ? "года" : "лет";
  return (
    <div className="confirm">
      <ul className="facts">
        <li>
          <span>Герой</span>
          <strong>{childName.trim()}{childAge ? `, ${age} ${years}` : ""}</strong>
        </li>
        {source === "free"
          ? <li><span>Мини-книга</span><strong>4 страницы · бесплатно</strong></li>
          : <li><span>Большая книга</span><strong>10 страниц и 2 панорамы</strong></li>}
        {!ownTheme && <li><span>Тема</span><strong>{classTitle}</strong></li>}
        {premise && <li className="story"><span>Завязка</span><strong>{premise}</strong></li>}
        {problem.trim() && <li className="story">
          <span>{ownTheme ? "Ваша тема" : detailQuestion || "Ваш пример"}</span>
          <strong>{problem.trim()}</strong>
        </li>}
        {whoTitle && <li><span>О ком</span><strong>{whoTitle}</strong></li>}
        {sceneTitle && <li><span>Как покажем</span><strong>{sceneTitle}</strong></li>}
        {!ownTheme && <li><span>История</span><strong>{registerLabel}</strong></li>}
        <li><span>Иллюстрации</span><strong>{styleTitle}</strong></li>
      </ul>
      {offlineCatalog && (
        <p className="note">Нет связи. Проверьте интернет и откройте приложение снова.</p>
      )}
      {!creditsLeft && <p className="note">Сейчас эта книга недоступна. Проверьте остаток в профиле.</p>}
      {creditsLeft && paymentsEnabled && source !== "free" && (
        <p className="note">
          {source === "single" ? "Разовая книга уже оплачена." : "Спишем одну книгу с баланса."}
        </p>
      )}
      <BookCover image={preview} title={ownTheme ? childName.trim() : classTitle} photo={portraitUrl} />
    </div>
  );
}
