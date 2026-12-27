import { BookPacks, bookLabel, packTitle } from "./BookPacks";
import { useLayoutEffect, useState } from "react";
import type { BookWizard } from "./useBookWizard";
import type { Character, Period, Store } from "./apiTypes";
import { Buy } from "./Buy";
import { PortraitEditor } from "./PortraitEditor";
import { explain } from "./wizard";
import { post, rub } from "./shop";

export function SubscriptionPanel({ wizard: w }: { wizard: BookWizard }) {
  const store = w.me?.store;
  // Browsing another child's subscription must not change the book in progress.
  const [picked, setPicked] = useState<string>();
  const child = w.savedCharacters.find(c => c.id === picked)
    ?? w.savedCharacters.find(c => store?.subscriptions.some(s => s.hero === c.id))
    ?? w.selectedCharacter ?? w.savedCharacters[0];
  if (!store) return <p className="quiet">Не удалось загрузить тарифы. Откройте профиль ещё раз.</p>;
  const { single, subscription } = store.prices;
  const product = store.prices[w.bookProduct] ? w.bookProduct : "single";
  const remaining = child ? store.book_counts?.[child.id] ?? 1 : 0;
  const period = store.subscriptions.find(s => s.hero === child?.id);
  const owned = child && store.singles.includes(child.id);
  const first = !store.subscriptions.length;
  const canSubscribe = subscription && !period && store.subscriptions.length < 2;
  const done = (data: Store) => {
    w.updateStore(data);
    setPicked(child?.id);
    w.setPlan(null);
  };
  if (child && w.plan) return <Checkout wizard={w} child={child} done={done} />;
  return <section className="family plans">
    {w.savedCharacters.length > 1 ? <label>Герой
      <select value={child.id} onChange={e => setPicked(e.target.value)}>
        {w.savedCharacters.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
    </label> : child && !period && <strong>Герой · {child.name}</strong>}
    {period && <Schedule key={period.id} wizard={w} period={period} child={child} />}
    {store.failed.map(issue => <Retry key={issue.id} issue={issue} wizard={w} />)}
    {store.subscriptions.filter(s => !s.next_at && s.hero !== child?.id).map(s => {
      const other = w.savedCharacters.find(c => c.id === s.hero);
      return other && <button key={s.id} className="ghost" onClick={() => setPicked(other.id)}>Закончить настройку · {other.name}</button>;
    })}
    {owned && <div className="shop-card">
      <strong>Доступно · {bookLabel(remaining)}</strong>
      {!w.editor && !w.childContext.editing && !w.creating && w.step !== "wait" &&
        (w.step === "hero" || w.step === "shop" || w.characterId === child.id)
        ? <button className="primary" onClick={() => w.openPaidBook(child)}>Выбрать тему</button>
        : <small>Герой · {child.name}. Завершите текущий шаг, чтобы выбрать тему.</small>}
    </div>}
    {!!single && <PlanOffers wizard={w} product={product} single={single} subscription={subscription}
      canSubscribe={Boolean(canSubscribe)} first={first} discount={store.discount}
      subscriptionTitle={first ? "Подписка на месяц" : "Второй герой"}
      subscriptionLede={first
        ? owned
          ? "Купленные книги остаются. Дальше — книга каждый день, всего 30 книг. Без автопродления."
          : "По книге каждый день, всего 30 книг. Настройте портреты и время доставки. Без автопродления."
        : "Ещё одна книга каждый день до конца действующей подписки."} />}
    {!period && !owned && !single && !canSubscribe
      ? <p className="quiet">Сейчас оформить покупку нельзя.</p>
      : !period && <small>В каждой книге 10 страниц истории и 2 панорамных разворота без текста.</small>}
    {!child && !!(single || subscription) && <small>Дальше — имя, возраст и фото ребёнка.</small>}
  </section>;
}

export function FamilyShop({ wizard: w }: { wizard: BookWizard }) {
  const child = w.selectedCharacter!;
  const store = w.me!.store!;
  const period = store.subscriptions.find(s => s.hero === child.id);
  const owned = store.singles.includes(child.id);
  const { single, subscription } = store.prices;
  const product = store.prices[w.bookProduct] ? w.bookProduct : "single";
  const remaining = child ? store.book_counts?.[child.id] ?? 1 : 0;
  const first = !store.subscriptions.length;
  const discount = store.discount ? ` · второй герой −${store.discount}%` : "";
  const done = (data: Store) => {
    const startedSingle = w.plan === "single";
    w.updateStore(data);
    w.setPlan(null);
    if (startedSingle) w.startBook("single");
  };
  if (w.plan) return <Checkout wizard={w} child={child} done={done} />;
  return <section className="family">
    {w.savedCharacters.length > 1 ? <label>Герой
      <select value={child.id} onChange={event => {
        const next = w.savedCharacters.find(c => c.id === event.target.value);
        if (next) w.onChooseDraft(next);
      }}>
        {w.savedCharacters.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
    </label> : !period && <strong>{child.name}</strong>}
    {period && <Schedule wizard={w} period={period} child={child} />}
    {store.failed?.map(issue => <Retry key={issue.id} issue={issue} wizard={w} />)}
    {w.me?.gift_available
      ? <button className="ghost" onClick={() => w.startBook("free")}>Мини-книга · бесплатно</button>
      : <small>{store.free_after ? `Следующая мини-книга бесплатно с ${new Date(store.free_after).toLocaleString("ru-RU", {dateStyle:"medium", timeStyle:"short"})}` : "Мини-книга уже создаётся"}</small>}
    {!w.me?.gift_available && !owned && !w.me?.books_balance && !single && !subscription && !period &&
      <button className="primary" onClick={() => w.openPanel("books")}>Открыть библиотеку</button>}
    {owned && <button className="primary" onClick={() => w.startBook("single")}>Выбрать тему · осталось {remaining}</button>}
    {w.me!.books_balance > 0 && <button className="ghost" onClick={() => w.startBook("balance")}>Использовать 1 книгу из {w.me!.books_balance}</button>}
    {!!single && !owned && <PlanOffers wizard={w} product={product} single={single} subscription={subscription}
      canSubscribe={Boolean(subscription && !period && store.subscriptions.length < 2)} first={first} discount={store.discount}
      subscriptionTitle={first ? "Книга каждый день" : "Подключить второго героя"}
      subscriptionLede={`${first ? "30 больших книг, выбор и правки портретов семьи" : "На оставшиеся дни подписки"}${discount}`} />}
    {store.subscriptions.filter(s => !s.next_at && s.hero !== child.id).map(s => {
      const other = w.savedCharacters.find(c => c.id === s.hero);
      return other && <button key={s.id} className="ghost" onClick={() => w.onChooseDraft(other)}>Закончить настройку · {other.name}</button>;
    })}
  </section>;
}

function PlanOffers({ wizard: w, product, single, subscription, canSubscribe, first, discount, subscriptionTitle, subscriptionLede }: {
  wizard: BookWizard; product: BookWizard["bookProduct"]; single: number; subscription?: number;
  canSubscribe: boolean; first: boolean; discount?: number; subscriptionTitle: string; subscriptionLede: string;
}) {
  const [focus, setFocus] = useState<"pack" | "subscription">("pack");
  useLayoutEffect(() => {
    if (!w.plan) setFocus("pack");
  }, [w.plan]);
  const choosePack = (key: typeof product) => {
    setFocus("pack");
    w.setPlan(null);
    w.setBookProduct(key);
  };
  const chooseSubscription = () => {
    setFocus("subscription");
    w.setPlan("subscription");
    queueMicrotask(() => w.stageRef.current?.scrollTo({ top: 0, behavior: "smooth" }));
  };
  return <>
    <BookPacks prices={w.me!.store!.prices} product={product} showProceed={focus === "pack"}
      select={choosePack} proceed={() => { setFocus("pack"); w.setPlan("single"); }} />
    {canSubscribe && subscription && <button type="button" className={`product${focus === "subscription" ? " on" : ""}`}
      aria-pressed={focus === "subscription"} onClick={chooseSubscription}>
      <strong>{subscriptionTitle}</strong>
      {first && <b>{rub(subscription)}</b>}
      <small>{subscriptionLede}</small>
      {!!discount && <em>Скидка на второго героя — {discount}%</em>}
    </button>}
  </>;
}

function Checkout({ wizard: w, child, done }: {
  wizard: BookWizard; child: Character; done: (data: Store) => void;
}) {
  const { plan, bookProduct: product } = w;
  const store = w.me!.store!;
  const { single, subscription } = store.prices;
  const canSubscribe = subscription && !store.subscriptions.some(s => s.hero === child.id) && store.subscriptions.length < 2;
  if (plan === "single" && !store.prices[w.bookProduct]) {
    return <p className="quiet">Этот вариант больше недоступен. Вернитесь к выбору количества книг.</p>;
  }
  if (plan === "single" && single) {
    return <section className="family">
      <p>{product === "single" ? "Выберите тему и стиль после покупки." : "Все книги для одного героя. Для каждой можно выбрать свою тему и стиль."}</p>
      <Buy initData={w.initData} product={product} label={`Купить · ${packTitle(product)}`} heroes={[child.id]} title={`${packTitle(product)} · ${child.name}`} done={done} />
    </section>;
  }
  if (plan === "subscription" && canSubscribe) {
    return <section className="family"><MonthlyCheckout wizard={w} child={child} done={done} /></section>;
  }
  return <p className="quiet">Тарифы изменились. Вернитесь к выбору.</p>;
}

function MonthlyCheckout({ wizard: w, child, done }: {
  wizard: BookWizard; child: Character; done: (data: Store) => void;
}) {
  const [second, setSecond] = useState("");
  const [clock, setClock] = useState("19:00");
  const first = !w.me!.store!.subscriptions.length;
  const partner = w.savedCharacters.find(c => c.id === second);
  return <div className="shop-card">
    {first && <><label>Когда присылать книгу?<input type="time" value={clock} onChange={e => setClock(e.target.value)} /></label>
      {w.savedCharacters.length > 1 && <label>Ещё одна ежедневная книга
        <select value={second} onChange={e => setSecond(e.target.value)}>
          <option value="">Только один герой</option>
          {w.savedCharacters.filter(c => c.id !== child.id).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select></label>}</>}
    {first && w.savedCharacters.length > 1 && <small>У каждого героя будет своя книга каждый день.</small>}
    {!clock && <small role="alert">Укажите часы и минуты</small>}
    <Buy key={second} initData={w.initData} product="subscription" label="Оформить подписку" clock={clock}
      heroes={partner && first ? [child.id, partner.id] : [child.id]}
      title={partner && first ? `${child.name} и ${partner.name}` : child.name} done={done} />
  </div>;
}

function Schedule({ wizard: w, period, child }: { wizard: BookWizard; period: Period; child: Character }) {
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

function Retry({ issue, wizard }: { issue: Store["failed"][number]; wizard: BookWizard }) {
  const [error, setError] = useState("");
  return <><button className="ghost" onClick={() => post<Store>(`subscriptions/retry/${issue.id}`, wizard.initData)
    .then(wizard.updateStore).catch(e => setError(explain(e)))}>
    Повторить выпуск · {issue.name} · {new Date(issue.date).toLocaleDateString("ru-RU")}
  </button>{error && <small>{error}</small>}</>;
}
