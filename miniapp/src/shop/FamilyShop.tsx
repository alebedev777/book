import { BookPacks, bookLabel, packTitle } from "./BookPacks";
import { useLayoutEffect, useState } from "react";
import type { ShopWizard } from "../wizard/useBookWizard";
import type { Character, Store } from "../api/apiTypes";
import { Buy } from "./Buy";
import { Retry, Schedule } from "./familyFrame";
import { rub } from "./shop";

export function SubscriptionPanel({ wizard }: { wizard: ShopWizard }) {
  const { session, hero, shop, chrome, context } = wizard;
  const store = session.me?.store;
  // Browsing another child's subscription must not change the book in progress.
  const [picked, setPicked] = useState<string>();
  const child = hero.savedCharacters.find(item => item.id === picked)
    ?? hero.savedCharacters.find(item => store?.subscriptions.some(period => period.hero === item.id))
    ?? hero.selectedCharacter ?? hero.savedCharacters[0];
  if (!store) return <p className="quiet">Не удалось загрузить тарифы. Откройте профиль ещё раз.</p>;
  const { single, subscription } = store.prices;
  const product = store.prices[shop.bookProduct] ? shop.bookProduct : "single";
  const remaining = child ? store.book_counts?.[child.id] ?? 1 : 0;
  const period = store.subscriptions.find(item => item.hero === child?.id);
  const owned = child && store.singles.includes(child.id);
  const first = !store.subscriptions.length;
  const canSubscribe = subscription && !period && store.subscriptions.length < 2;
  const done = async (data: Store) => {
    session.updateStore(data);
    setPicked(child?.id);
    shop.setPlan(null);
    await session.refreshMe();
  };
  if (child && shop.plan) return <Checkout wizard={wizard} child={child} done={done} />;
  return <section className="family plans">
    <HeroPicker
      characters={hero.savedCharacters}
      child={child}
      period={Boolean(period)}
      onPick={setPicked}
      idleLabel={child ? `Герой · ${child.name}` : undefined}
    />
    {period && child && <Schedule key={period.id} wizard={wizard} period={period} child={child} />}
    {store.failed.map(issue => <Retry key={issue.id} issue={issue} wizard={wizard} />)}
    {store.subscriptions.filter(item => !item.next_at && item.hero !== child?.id).map(item => {
      const other = hero.savedCharacters.find(saved => saved.id === item.hero);
      return other && <button key={item.id} className="ghost" onClick={() => setPicked(other.id)}>Закончить настройку · {other.name}</button>;
    })}
    {owned && child && <div className="shop-card">
      <strong>Доступно · {bookLabel(remaining)}</strong>
      {!hero.editor && !context.childContext.editing && !hero.creating && chrome.step !== "wait" &&
        (chrome.step === "hero" || chrome.step === "shop" || hero.characterId === child.id)
        ? <button className="primary" onClick={() => shop.openPaidBook(child)}>Выбрать тему</button>
        : <small>Герой · {child.name}. Завершите текущий шаг, чтобы выбрать тему.</small>}
    </div>}
    {!!single && <PlanOffers wizard={wizard} product={product} subscription={subscription}
      prices={store.prices} canSubscribe={Boolean(canSubscribe)} first={first} discount={store.discount}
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

export function FamilyShop({ wizard }: { wizard: ShopWizard }) {
  const { session, hero, shop } = wizard;
  const child = hero.selectedCharacter;
  const store = session.me?.store;
  if (!child || !store) return <p className="quiet">Выберите героя, чтобы открыть магазин.</p>;
  const period = store.subscriptions.find(item => item.hero === child.id);
  const owned = store.singles.includes(child.id);
  const { single, subscription } = store.prices;
  const product = store.prices[shop.bookProduct] ? shop.bookProduct : "single";
  const remaining = child ? store.book_counts?.[child.id] ?? 1 : 0;
  const first = !store.subscriptions.length;
  const discount = store.discount ? ` · второй герой −${store.discount}%` : "";
  const done = async (data: Store) => {
    const startedSingle = shop.plan === "single";
    session.updateStore(data);
    shop.setPlan(null);
    await session.refreshMe();
    if (startedSingle) shop.startBook("single");
  };
  if (shop.plan) return <Checkout wizard={wizard} child={child} done={done} />;
  return <section className="family">
    <HeroPicker
      characters={hero.savedCharacters}
      child={child}
      period={Boolean(period)}
      onPick={id => {
        const next = hero.savedCharacters.find(item => item.id === id);
        if (next) hero.onChooseDraft(next);
      }}
      idleLabel={child.name}
    />
    {period && <Schedule wizard={wizard} period={period} child={child} />}
    {store.failed?.map(issue => <Retry key={issue.id} issue={issue} wizard={wizard} />)}
    {session.me?.gift_available
      ? <button className="ghost" onClick={() => shop.startBook("free")}>Мини-книга · бесплатно</button>
      : <small>{store.free_after ? `Следующая мини-книга бесплатно с ${new Date(store.free_after).toLocaleString("ru-RU", {dateStyle:"medium", timeStyle:"short"})}` : "Мини-книга уже создаётся"}</small>}
    {!session.me?.gift_available && !owned && !session.me?.books_balance && !single && !subscription && !period &&
      <button className="primary" onClick={() => wizard.chrome.openPanel("books")}>Открыть библиотеку</button>}
    {owned && <button className="primary" onClick={() => shop.startBook("single")}>Выбрать тему · осталось {remaining}</button>}
    {(session.me?.books_balance ?? 0) > 0 && <button className="ghost" onClick={() => shop.startBook("balance")}>Использовать 1 книгу из {session.me?.books_balance}</button>}
    {!!single && !owned && <PlanOffers wizard={wizard} prices={store.prices} product={product} subscription={subscription}
      canSubscribe={Boolean(subscription && !period && store.subscriptions.length < 2)} first={first} discount={store.discount}
      subscriptionTitle={first ? "Книга каждый день" : "Подключить второго героя"}
      subscriptionLede={`${first ? "30 больших книг, выбор и правки портретов семьи" : "На оставшиеся дни подписки"}${discount}`} />}
    {store.subscriptions.filter(item => !item.next_at && item.hero !== child.id).map(item => {
      const other = hero.savedCharacters.find(saved => saved.id === item.hero);
      return other && <button key={item.id} className="ghost" onClick={() => hero.onChooseDraft(other)}>Закончить настройку · {other.name}</button>;
    })}
  </section>;
}

function HeroPicker({ characters, child, period, onPick, idleLabel }: {
  characters: Character[];
  child: Character | undefined;
  period: boolean;
  onPick: (id: string) => void;
  idleLabel?: string;
}) {
  if (characters.length > 1 && child) {
    return <label>Герой
      <select value={child.id} onChange={event => onPick(event.target.value)}>
        {characters.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>
    </label>;
  }
  if (child && !period && idleLabel) return <strong>{idleLabel}</strong>;
  return null;
}

function PlanOffers({ wizard, prices, product, subscription, canSubscribe, first, discount, subscriptionTitle, subscriptionLede }: {
  wizard: ShopWizard; prices: Record<string, number>; product: ShopWizard["shop"]["bookProduct"]; subscription?: number;
  canSubscribe: boolean; first: boolean; discount?: number; subscriptionTitle: string; subscriptionLede: string;
}) {
  const { shop, chrome } = wizard;
  const [focus, setFocus] = useState<"pack" | "subscription">("pack");
  useLayoutEffect(() => {
    if (!shop.plan) setFocus("pack");
  }, [shop.plan]);
  const choosePack = (key: typeof product) => {
    setFocus("pack");
    shop.setPlan(null);
    shop.setBookProduct(key);
  };
  const chooseSubscription = () => {
    setFocus("subscription");
    shop.setPlan("subscription");
    queueMicrotask(() => chrome.stageRef.current?.scrollTo({ top: 0, behavior: "smooth" }));
  };
  return <>
    <BookPacks prices={prices} product={product} showProceed={focus === "pack"}
      select={choosePack} proceed={() => { setFocus("pack"); shop.setPlan("single"); }} />
    {canSubscribe && subscription && <button type="button" className={`product${focus === "subscription" ? " on" : ""}`}
      aria-pressed={focus === "subscription"} onClick={chooseSubscription}>
      <strong>{subscriptionTitle}</strong>
      {first && <b>{rub(subscription)}</b>}
      <small>{subscriptionLede}</small>
      {!!discount && <em>Скидка на второго героя — {discount}%</em>}
    </button>}
  </>;
}

function Checkout({ wizard, child, done }: {
  wizard: ShopWizard; child: Character; done: (data: Store) => void | Promise<void>;
}) {
  const { session, shop } = wizard;
  const { plan, bookProduct: product } = shop;
  const store = session.me?.store;
  if (!store) return <p className="quiet">Не удалось загрузить тарифы. Откройте профиль ещё раз.</p>;
  const { single, subscription } = store.prices;
  const canSubscribe = subscription && !store.subscriptions.some(item => item.hero === child.id) && store.subscriptions.length < 2;
  if (plan === "single" && !store.prices[shop.bookProduct]) {
    return <p className="quiet">Этот вариант больше недоступен. Вернитесь к выбору количества книг.</p>;
  }
  if (plan === "single" && single) {
    return <section className="family">
      <p>{product === "single" ? "Выберите тему и стиль после покупки." : "Все книги для одного героя. Для каждой можно выбрать свою тему и стиль."}</p>
      <Buy initData={session.initData} product={product} label={`Купить · ${packTitle(product)}`} heroes={[child.id]} title={`${packTitle(product)} · ${child.name}`} done={done} />
    </section>;
  }
  if (plan === "subscription" && canSubscribe) {
    return <section className="family"><MonthlyCheckout wizard={wizard} child={child} done={done} /></section>;
  }
  return <p className="quiet">Тарифы изменились. Вернитесь к выбору.</p>;
}

function MonthlyCheckout({ wizard, child, done }: {
  wizard: ShopWizard; child: Character; done: (data: Store) => void;
}) {
  const { session, hero } = wizard;
  const [second, setSecond] = useState("");
  const [clock, setClock] = useState("19:00");
  const first = !session.me?.store?.subscriptions.length;
  const partner = hero.savedCharacters.find(item => item.id === second);
  return <div className="shop-card">
    {first && <><label>Когда присылать книгу?<input type="time" value={clock} onChange={event => setClock(event.target.value)} /></label>
      {hero.savedCharacters.length > 1 && <label>Ещё одна ежедневная книга
        <select value={second} onChange={event => setSecond(event.target.value)}>
          <option value="">Только один герой</option>
          {hero.savedCharacters.filter(item => item.id !== child.id).map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></label>}</>}
    {first && hero.savedCharacters.length > 1 && <small>У каждого героя будет своя книга каждый день.</small>}
    {!clock && <small role="alert">Укажите часы и минуты</small>}
    <Buy key={second} initData={session.initData} product="subscription" label="Оформить подписку" clock={clock}
      heroes={partner && first ? [child.id, partner.id] : [child.id]}
      title={partner && first ? `${child.name} и ${partner.name}` : child.name} done={done} />
  </div>;
}
