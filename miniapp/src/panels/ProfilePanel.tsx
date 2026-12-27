import { countForm, voices } from "../lib/counts";
import type { Me } from "../api/api";
import { SupportButton } from "./SupportButton";

export function ProfilePanel({
  me,
  generated,
  initData,
  onSuggest,
  onSubscription,
}: {
  me: Me | null;
  generated: number | undefined;
  initData: string;
  onSuggest: () => void;
  onSubscription: () => void;
}) {
  const name = me?.user.first_name || "Вы";
  const photo = me?.user.photo_url;
  const prepaid = Object.values(me?.store?.book_counts ?? {}).reduce((sum, n) => sum + n, 0);

  return (
    <div className="panel">
      <div className="profile-card">
        {photo ? <img src={photo} alt="" /> : <span>{name.slice(0, 1).toUpperCase()}</span>}
        <div>
          <strong>{name}</strong>
          {me?.user.username ? <em>@{me.user.username}</em> : null}
        </div>
      </div>
      <div className="stat-row">
        <div className="stat"><strong>{generated ?? "…"}</strong><span>{countForm(generated ?? 0, "готовая книга", "готовые книги", "готовых книг")}</span></div>
        {(me?.payments_enabled || prepaid > 0) && <div className="stat"><strong>{(me?.books_balance ?? 0) + prepaid}</strong><span>на балансе</span></div>}
        {me?.store && <div className="stat"><strong>{me.store.video_balance}</strong><span>{voices(me.store.video_balance)}</span></div>}
      </div>
      <button type="button" className="primary" onClick={onSubscription}>Подписка</button>
      <SupportButton initData={initData} />
      <button type="button" className="ghost" onClick={onSuggest}>
        Предложить улучшение
      </button>
    </div>
  );
}
