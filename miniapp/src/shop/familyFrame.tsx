import { useState } from "react";
import type { Character, Period, Store } from "../api/apiTypes";
import { PortraitEditor } from "./PortraitEditor";
import type { ShopWizard } from "../wizard/useBookWizard";
import { canEditHero, explain } from "../wizard/wizard";
import { post } from "./shop";

export function Schedule({ wizard, period, child }: { wizard: ShopWizard; period: Period; child: Character }) {
  const { session, shop, chrome, hero, context } = wizard;
  const draft = shop.scheduleDrafts[period.id];
  const [open, setOpen] = useState(!period.next_at || !!draft);
  const { theme, clock, style, send } = draft ?? period;
  function change(patch: Partial<Pick<Period, "theme" | "clock" | "style" | "send">>) {
    shop.setScheduleDrafts(all => ({ ...all, [period.id]: { theme, clock, style, send, ...patch } }));
  }
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function save() {
    setBusy(true);
    try {
      session.updateStore(await post<Store>(`subscriptions/${period.id}`, session.initData,
        { style, clock, theme: theme ?? "", send: String(send), zone: period.zone }));
      shop.setScheduleDrafts(all => ({ ...all, [period.id]: undefined }));
      setError("");
      setOpen(false);
    } catch (reason) { setError(explain(reason)); }
    finally { setBusy(false); }
  }
  return <div className="shop-card">
    <strong>Подписка · {child.name}</strong>
    {chrome.panel !== "subscription" && <div className="print-links">
      {canEditHero(session.me, child.id) && <>
        <button className="text-link" onClick={() => hero.onBeginEdit(child)}>Имя и фото</button>
        <button className="text-link" onClick={() => context.onEditContext(child, "near_people")}>Близкие</button>
      </>}
      <button className="text-link" onClick={() => context.onEditContext(child, "child_profile")}>Интересы</button>
    </div>}
    <small>Осталось выпусков — {period.remaining}. {period.next_at
      ? `Следующий — ${new Date(period.next_at).toLocaleString("ru-RU",{timeZone: period.zone, dateStyle:"short", timeStyle:"short"})}`
      : "Выберите образы или оставьте автоматические. До старта книги сохраняются."}</small>
    {period.remaining <= 3 && <small>Подписка скоро закончится. После последнего выпуска можно купить новый месяц.</small>}
    {period.next_at && <button className="ghost" onClick={() => setOpen(!open)}>{open ? "Свернуть" : "Изменить образы и расписание"}</button>}
    {open && <>
      <label>Стиль<select value={style} onChange={event => change({ style: event.target.value })}>
        {session.styles.map(item => <option key={item.id} value={item.id}>{item.title_ru}</option>)}
      </select></label>
      <PortraitEditor child={child} style={style} initData={session.initData} saved={session.refreshMe} />
      <label>Время · {period.zone}<input type="time" value={clock} onChange={event => change({ clock: event.target.value })} /></label>
      {!clock && <small role="alert">Укажите часы и минуты</small>}
      <label>Идея для следующего выпуска<textarea maxLength={500} value={theme ?? ""} onChange={event => change({ theme: event.target.value })} placeholder="Если оставить пустым, мы придумаем сами" /></label>
      <label className="check-line"><input type="checkbox" checked={send} onChange={event => change({ send: event.target.checked })} />Отправлять в чат</label>
      {!send && <small>Книги продолжат появляться в библиотеке.</small>}
      {error && <p className="error">{error}</p>}
      <button className="primary" disabled={!clock || busy} onClick={save}>{busy ? "Сохраняем…" : period.next_at ? "Сохранить расписание" : "Начать подписку"}</button>
    </>}
  </div>;
}

export function Retry({ issue, wizard }: { issue: Store["failed"][number]; wizard: ShopWizard }) {
  const [error, setError] = useState("");
  return <><button className="ghost" onClick={() => post<Store>(`subscriptions/retry/${issue.id}`, wizard.session.initData)
    .then(wizard.session.updateStore).catch(reason => setError(explain(reason)))}>
    Повторить выпуск · {issue.name} · {new Date(issue.date).toLocaleDateString("ru-RU")}
  </button>{error && <small>{error}</small>}</>;
}
