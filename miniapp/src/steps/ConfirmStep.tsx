import type { Me } from "../api";
import { BookCover } from "../BookCover";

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
  me,
  premise,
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
  me: Me | null;
  premise?: string;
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
        {!ownTheme && <li><span>Тема</span><strong>{classTitle}</strong></li>}
        {premise && <li className="story"><span>Завязка</span><strong>{premise}</strong></li>}
        {problem.trim() && <li className="story">
          <span>{ownTheme ? "Ваша тема" : "Ваш пример"}</span>
          <strong>{problem.trim()}</strong>
        </li>}
        {whoTitle && <li><span>О ком</span><strong>{whoTitle}</strong></li>}
        {sceneTitle && <li><span>Как покажем</span><strong>{sceneTitle}</strong></li>}
        {!ownTheme && <li><span>История</span><strong>{registerLabel}</strong></li>}
        <li><span>Иллюстрации</span><strong>{styleTitle}</strong></li>
        {me?.gift_available && <li><span>В подарок</span><strong>Мини-книга</strong></li>}
      </ul>
      {offlineCatalog && (
        <p className="note">Нет связи. Проверьте интернет и откройте приложение снова.</p>
      )}
      {paymentsEnabled && !me?.gift_available && (
        <p className="note">
          {creditsLeft ? "Спишем одну книгу с баланса." : "Откройте «Баланс» в боте и выберите пакет книг."}
        </p>
      )}
      <BookCover image={preview} title={ownTheme ? childName.trim() : classTitle} photo={portraitUrl} />
    </div>
  );
}
