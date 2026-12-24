import { useEffect, useState } from "react";
import { post, rub } from "./shop";
import { explain } from "./wizard";
import type { Store } from "./apiTypes";

type Offer = { id: string; amount: number; start?: string; zone?: string; count?: number; discount?: number };

export function Buy({ initData, product, heroes = [], clock = "19:00", title, done }: {
  initData: string; product: string; heroes?: string[]; clock?: string; title: string;
  done: (store: Store) => void;
}) {
  const [offer, setOffer] = useState<Offer>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  const ids = heroes.join(",");
  useEffect(() => {
    let cancelled = false;
    setOffer(undefined);
    setError("");
    post<Offer>("offers", initData, { product, heroes: ids ? ids.split(",") : [], clock,
      zone: Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Moscow" })
      .then(result => { if (!cancelled) setOffer(result); })
      .catch(e => { if (!cancelled) setError(explain(e)); });
    return () => { cancelled = true; };
  }, [initData, product, ids, clock, reload]);
  async function buy() {
    if (!offer || busy) return;
    setBusy(true);
    setError("");
    try { done(await post<Store>(`offers/${offer.id}/buy`, initData)); }
    catch (e) { setError(explain(e)); }
    finally { setBusy(false); }
  }
  return <div className="buy">
    <strong>{title}</strong>
    {offer?.start && <small>Выпусков — {offer.count}. После настройки первая книга выйдет не раньше {new Date(offer.start).toLocaleString("ru-RU", {timeZone: offer.zone, dateStyle:"short", timeStyle:"short"})} ({offer.zone}).
      {!!offer.discount && ` Скидка на второго героя ${offer.discount}%.`} Без автопродления.</small>}
    <small>Тестовый режим. Деньги не спишутся.</small>
    {error && <p className="error">{error} <button className="text-link" onClick={() => setReload(n => n + 1)}>Обновить</button></p>}
    <button className="primary" disabled={!offer || busy} onClick={buy}>{busy ? "Оформляем…" : offer ? `Купить · ${rub(offer.amount)}` : "Уточняем цену…"}</button>
  </div>;
}
