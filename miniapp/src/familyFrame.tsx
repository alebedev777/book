import { useState } from "react";
import type { Character, Period, Store } from "./apiTypes";
import { PortraitEditor } from "./PortraitEditor";
import type { ShopWizard } from "./useBookWizard";
import { explain } from "./wizard";
import { post } from "./shop";

export function Schedule({ wizard: w, period, child }: { wizard: ShopWizard; period: Period; child: Character }) {
  const draft = w.scheduleDrafts[period.id];
  const [open, setOpen] = useState(!period.next_at || !!draft);
  const { theme, clock, style, send } = draft ?? period;
  function change(patch: Partial<Pick<Period, "theme" | "clock" | "style" | "send">>) {
    w.setScheduleDrafts(all => ({ ...all, [period.id]: { theme, clock, style, send, ...patch } }));
  }
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function save() {
    setBusy(true);
    try {
      w.updateStore(await post<Store>(`subscriptions/${period.id}`, w.initData,
        { style, clock, theme: theme ?? "", send: String(send), zone: period.zone }));
      w.setScheduleDrafts(all => ({ ...all, [period.id]: undefined }));
      setError("");
      setOpen(false);
    } catch (e) { setError(explain(e)); }
    finally { setBusy(false); }
  }
  return <div className="shop-card">
    <strong>Подписка · {child.name}</strong>
    {w.panel !== "subscription" && <div className="print-links">
      <button className="text-link" onClick={() => w.onBeginEdit(child)}>Имя и фото</button>
      <button className="text-link" onClick={() => w.onEditContext(child, "near_people")}>Близкие</button>
      <button className="text-link" onClick={() => w.onEditContext(child, "child_profile")}>Интересы</button>
    </div>}
    <small>Осталось выпусков — {period.remaining}. {period.next_at
      ? `Следующий — ${new Date(period.next_at).toLocaleString("ru-RU",{timeZone: period.zone, dateStyle:"short", timeStyle:"short"})}`
      : "Выберите образы или оставьте автоматические. До старта книги сохраняются."}</small>
    {period.remaining <= 3 && <small>Подписка скоро закончится. После последнего выпуска можно купить новый месяц.</small>}
    {period.next_at && <button className="ghost" onClick={() => setOpen(!open)}>{open ? "Свернуть" : "Изменить образы и расписание"}</button>}
    {open && <>
      <label>Стиль<select value={style} onChange={e => change({ style: e.target.value })}>
        {w.styles.map(s => <option key={s.id} value={s.id}>{s.title_ru}</option>)}
      </select></label>
      <PortraitEditor child={child} style={style} initData={w.initData} saved={w.refreshMe} />
      <label>Время · {period.zone}<input type="time" value={clock} onChange={e => change({ clock: e.target.value })} /></label>
      {!clock && <small role="alert">Укажите часы и минуты</small>}
      <label>Идея для следующего выпуска<textarea maxLength={500} value={theme ?? ""} onChange={e => change({ theme: e.target.value })} placeholder="Если оставить пустым, мы придумаем сами" /></label>
      <label className="check-line"><input type="checkbox" checked={send} onChange={e => change({ send: e.target.checked })} />Отправлять в чат</label>
      {!send && <small>Книги продолжат появляться в библиотеке.</small>}
      {error && <p className="error">{error}</p>}
      <button className="primary" disabled={!clock || busy} onClick={save}>{busy ? "Сохраняем…" : period.next_at ? "Сохранить расписание" : "Начать подписку"}</button>
    </>}
  </div>;
}

export function Retry({ issue, wizard }: { issue: Store["failed"][number]; wizard: ShopWizard }) {
  const [error, setError] = useState("");
  return <><button className="ghost" onClick={() => post<Store>(`subscriptions/retry/${issue.id}`, wizard.initData)
    .then(wizard.updateStore).catch(e => setError(explain(e)))}>
    Повторить выпуск · {issue.name} · {new Date(issue.date).toLocaleDateString("ru-RU")}
  </button>{error && <small>{error}</small>}</>;
}
