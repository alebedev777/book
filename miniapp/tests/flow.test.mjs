import assert from "node:assert/strict";
import { after, test } from "node:test";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const vite = await createServer({
  server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { noDiscovery: true },
});
after(() => vite.close());
const { withCharacter, explain, canEditHero, bookChoices, bookFlow, progressSteps } = await vite.ssrLoadModule("/src/wizard/wizard.ts");
const { WizardDock, WizardHeader } = await vite.ssrLoadModule("/src/ui/WizardChrome.tsx");
const { WizardStage } = await vite.ssrLoadModule("/src/wizard/WizardStage.tsx");
const { asWizard } = await import("./wizardFixture.mjs");
const { screenCopy } = await vite.ssrLoadModule("/src/wizard/screenCopy.ts");
const { ConfirmStep } = await vite.ssrLoadModule("/src/steps/ConfirmStep.tsx");
const { DetailStep } = await vite.ssrLoadModule("/src/steps/DetailStep.tsx");
const { storySelection } = await vite.ssrLoadModule("/src/wizard/wizardView.ts");
const { orderForm } = await vite.ssrLoadModule("/src/api/orderForm.ts");
const { WaitStep } = await vite.ssrLoadModule("/src/steps/WaitStep.tsx");
const { bindViewport, releaseKeyboard } = await vite.ssrLoadModule("/src/lib/telegram.ts");

const props = {
  childName: "Лена", childAge: "4", classTitle: "Новый сад",
  problem: "Не хочет расставаться утром", registerLabel: "Без волшебства",
  styleTitle: "Аниме", paymentsEnabled: true, creditsLeft: true,
};
const confirm = (extra) => renderToStaticMarkup(createElement(ConfirmStep, { ...props, ...extra }));

test("У сохранённого героя есть Дальше, на экране выбора нет витрины и печати", () => {
  const child = { id: "m", name: "Миша", photo_url: "test", looks: [
    { status: "ready", style_id: "watercolor", image_url: "look", title_ru: "Акварель" },
  ] };
  for (const prices of [{}, { single: 29900, subscription: 299000 }]) {
    const me = { books_balance: 0, gift_available: true, store: { prices, singles: [], subscriptions: [] } };
    const wizard = { step: "hero", panel: null, hasSaved: true, selectedCharacter: child,
      savedCharacters: [child], characterId: child.id, me, canAdvance: true };
    const html = renderToStaticMarkup(createElement(WizardStage, { wizard: asWizard(wizard) }));
    assert.match(html, /Миша.*Акварель.*О ребёнке.*Близкие.*Добавить ребёнка/);
    assert.doesNotMatch(html, /мини-книгу|печать|озвучк|Большая книга|Книга каждый день|class="family"/i);
    const dock = renderToStaticMarkup(createElement(WizardDock, wizard));
    assert.match(dock, /class="primary">Дальше<\/button>/);
    assert.deepEqual(bookChoices(me, "m"), ["free"]);
  }
});

test("Новая книга учитывает только покупки выбранного ребёнка и не списывает баланс вместо подарка", () => {
  const me = { books_balance: 0, gift_available: false, store: { singles: ["a"] } };
  assert.deepEqual(bookChoices(me, "b"), []);
  assert.deepEqual(bookChoices(me, "a"), ["single"]);
  me.books_balance = 1;
  assert.deepEqual(bookChoices(me, "b"), ["balance"]);
  me.gift_available = true;
  assert.deepEqual(bookChoices(me, "a"), ["free", "single", "balance"]);
});

test("Режим совпадает в выборе и подтверждении, заказ сохраняет код", () => {
  for (const [register, label] of [["life", "Без волшебства"], ["wonder", "Волшебство"]]) {
    const input = { register, problem: "", doors: [], styles: [], whoCustom: "", sceneCustom: "" };
    const detail = renderToStaticMarkup(createElement(DetailStep, input));
    const { registerLabel } = storySelection(input);
    assert.match(detail, new RegExp(`aria-pressed="true"[^>]*>${label}</button>`));
    assert.ok(confirm({ registerLabel }).includes(label));
    assert.equal(orderForm(input).get("story_register"), register);
  }
});

test("Добавление ребёнка сохраняет подарок при нулевом балансе", () => {
  const profile = { characters: [], books_balance: 0, gift_available: true, payments_enabled: true };
  const me = withCharacter(profile, { id: 1 });
  assert.deepEqual(me, { ...profile, characters: [{ id: 1 }] });
  const html = confirm({ me, source: "single" });
  assert.match(html, /10 страниц и 2 панорамы/);
  assert.doesNotMatch(html, /Мини-книга/);
  assert.doesNotMatch(html, /Спишем|Баланс|Дверь/);
  assert.match(html, /Лена, 4 года/);
  assert.ok(html.includes(props.problem) && html.indexOf(props.problem) < html.indexOf("cover-art"));
});

test("Бесплатный заказ сохраняет те же поля истории и стиль, включая свою тему", () => {
  const story = { requestId: "attempt", characterId: "hero", styleId: "anime", register: "wonder",
    doorId: "peers", classId: "pretend-play", problem: "Строим маяк", who: "Мама", scene: "literal" };
  for (const input of [story, { ...story, own: true, ownTheme: "Домик на луне" }]) {
    const mini = Object.fromEntries(orderForm({ ...input, source: "free" }));
    const full = Object.fromEntries(orderForm({ ...input, source: "single" }));
    assert.deepEqual(mini, { ...full, source: "free" });
    assert.equal(mini.style_id, "anime");
    assert.equal(mini.story_problem, input.ownTheme ?? story.problem);
    assert.equal(mini.story_register, "wonder");
  }
  const html = confirm({ source: "free" });
  assert.match(html, /Мини-книга.*4 страницы · бесплатно/);
  assert.match(html, /Аниме/);
  assert.doesNotMatch(html, /Спишем|оплачена|панорамы|Большая книга/);
});

test("Редактирование имени и фото открыто только для оплаченного героя", () => {
  const me = { characters: [
    { id: "a", family_setup_open: false },
    { id: "b", family_setup_open: true },
    { id: "c", family_setup_open: true },
  ], gift_available: true,
    store: { subscriptions: [{ hero: "b" }], singles: ["c"], video_balance: 5 } };
  assert.equal(canEditHero(me, "a"), false);
  assert.equal(canEditHero(me, "b"), true);
  assert.equal(canEditHero(me, "c"), true);
  assert.equal(canEditHero({ characters: [{ id: "a" }] }, "a"), true);
  assert.deepEqual(withCharacter(me, { id: "a", context: {} }).characters.map(c => c.id), ["a", "b", "c"]);
});

test("Своя тема показывает слова родителя без полей готовой темы", () => {
  const html = confirm({ ownTheme: true, classTitle: "Своя тема" });
  assert.ok(html.includes(props.problem));
  assert.doesNotMatch(html, /Своя тема|Без волшебства|Дверь/);
  assert.match(html, /Спишем одну книгу/);
  assert.match(confirm({ creditsLeft: false }), /Проверьте остаток/);
});

test("При сбое нет обещания PDF, технических деталей и индикатора прогресса", () => {
  const copy = screenCopy({ step: "wait", orderStatus: "failed" });
  const html = renderToStaticMarkup(createElement(WaitStep, {
    order: { status: "failed", error_message: "INTERNAL_ERROR" },
  }));
  assert.match(copy.title, /Не удалось/);
  assert.match(html, /Вернуться к подтверждению.*Поддержка.*Очистить и начать заново/);
  assert.doesNotMatch(copy.lede + html + explain(new Error("INTERNAL_ERROR")), /PDF|INTERNAL_ERROR|progress/);
});

function animationFrames() {
  const callbacks = new Map();
  let next = 0;
  return {
    requestAnimationFrame(fn) { callbacks.set(++next, fn); return next; },
    cancelAnimationFrame(id) { callbacks.delete(id); },
    pending() { return callbacks.size; },
    flush() {
      const queued = [...callbacks.values()];
      callbacks.clear();
      queued.forEach(fn => fn());
    },
  };
}

test("Экранная клавиатура прячет навигацию, а смена шага возвращает её до закрытия клавиатуры", (t) => {
  const frames = animationFrames();
  const viewport = Object.assign(new EventTarget(), { height: 800, offsetTop: 0 });
  const styles = new Map();
  const root = { style: { setProperty: (key, value) => styles.set(key, value) }, dataset: {}, removeAttribute() { delete this.dataset.keyboard; } };
  globalThis.HTMLTextAreaElement = class {};
  globalThis.window = { ...frames, visualViewport: viewport, innerHeight: 800, scrollTo() {}, clearTimeout, setTimeout };
  globalThis.document = Object.assign(new EventTarget(), {
    documentElement: root, body: {}, activeElement: new HTMLTextAreaElement(),
  });
  t.after(() => {
    delete globalThis.window;
    delete globalThis.document;
    delete globalThis.HTMLTextAreaElement;
  });
  const unbind = bindViewport();
  assert.equal(root.dataset.keyboard, undefined);
  const stage = { scrollTop: 0, getBoundingClientRect: () => ({ top: 100, bottom: viewport.height }) };
  document.activeElement.closest = () => stage;
  document.activeElement.getBoundingClientRect = () => ({
    top: 580 - stage.scrollTop, bottom: 640 - stage.scrollTop, height: 60,
  });
  viewport.height = 460;
  viewport.dispatchEvent(new Event("resize"));
  viewport.dispatchEvent(new Event("scroll"));
  assert.equal(frames.pending(), 1);
  assert.equal(stage.scrollTop, 0);
  frames.flush();
  assert.equal(root.dataset.keyboard, "open");
  assert.equal(stage.scrollTop, 192, "Поле полностью видно над клавиатурой");
  viewport.dispatchEvent(new Event("scroll"));
  frames.flush();
  assert.equal(stage.scrollTop, 192, "Видимое поле остаётся на месте");
  releaseKeyboard();
  assert.equal(root.dataset.keyboard, undefined);
  assert.equal(styles.get("--app-height"), "460px", "Переход не разворачивает форму раньше клавиатуры");
  viewport.dispatchEvent(new Event("resize"));
  frames.flush();
  assert.equal(root.dataset.keyboard, undefined);
  document.activeElement = null;
  viewport.height = 800;
  viewport.dispatchEvent(new Event("resize"));
  frames.flush();
  assert.equal(root.dataset.keyboard, undefined);
  assert.equal(styles.get("--app-height"), "800px");
  assert.equal(root.dataset.keyboardRestoring, "true", "Один большой скачок высоты сглаживается");
  unbind();
});

test("Фокус без перекрытия сохраняет навигацию, закрытие клавиатуры не требует потери фокуса", (t) => {
  const frames = animationFrames();
  const viewport = Object.assign(new EventTarget(), { height: 800, offsetTop: 0 });
  const root = { style: { setProperty() {} }, dataset: {}, removeAttribute() { delete this.dataset.keyboard; } };
  const timers = new Map();
  let timerId = 0;
  globalThis.HTMLElement = class {
    blur() {
      document.activeElement = null;
      document.dispatchEvent(new Event("focusout"));
    }
  };
  globalThis.HTMLInputElement = class extends HTMLElement {
    constructor(type) { super(); this.type = type; }
  };
  globalThis.HTMLTextAreaElement = class extends HTMLElement {};
  globalThis.window = { ...frames,
    visualViewport: viewport, innerHeight: 800, scrollTo() {},
    setTimeout(callback) { timers.set(++timerId, callback); return timerId; },
    clearTimeout(id) { timers.delete(id); },
  };
  globalThis.document = Object.assign(new EventTarget(), {
    documentElement: root, body: {}, activeElement: null,
  });
  const unbind = bindViewport();
  t.after(() => {
    document.activeElement = null;
    viewport.height = window.innerHeight = 800;
    viewport.dispatchEvent(new Event("resize"));
    frames.flush();
    unbind();
    for (const key of ["window", "document", "HTMLElement", "HTMLInputElement", "HTMLTextAreaElement"]) delete globalThis[key];
  });
  function focus(field) {
    document.activeElement?.blur();
    document.activeElement = field;
    const event = new Event("focusin");
    Object.defineProperty(event, "target", { value: field });
    document.dispatchEvent(event);
    for (const callback of timers.values()) callback();
    timers.clear();
  }
  const stage = { scrollTop: 0, getBoundingClientRect: () => ({ top: 0, bottom: viewport.height }) };
  // Telegram may report the full viewport while its keyboard is opening.
  for (const field of [new HTMLInputElement("text"), new HTMLInputElement("number"), new HTMLTextAreaElement()]) {
    field.closest = () => stage;
    field.getBoundingClientRect = () => ({ top: 120, bottom: 160, height: 40 });
    focus(field);
    assert.equal(stage.scrollTop, 0);
    frames.flush();
    assert.equal(root.dataset.keyboard, undefined);
    viewport.height = window.innerHeight = 460;
    viewport.dispatchEvent(new Event("resize"));
    frames.flush();
    assert.equal(root.dataset.keyboard, "open");
    viewport.height = window.innerHeight = 800;
    viewport.dispatchEvent(new Event("resize"));
    frames.flush();
    assert.equal(root.dataset.keyboard, undefined);
  }
  viewport.height = 460;
  releaseKeyboard();
  assert.equal(root.dataset.keyboard, undefined);
  focus(new HTMLInputElement("text"));
  frames.flush();
  assert.equal(root.dataset.keyboard, "open", "New input must cancel the previous step's keyboard closing delay");
  document.activeElement.blur();
  viewport.dispatchEvent(new Event("resize"));
  frames.flush();
  assert.equal(root.dataset.keyboard, "open", "Blur alone must not reveal buttons while the keyboard is visible");
  viewport.height = 800;
  viewport.dispatchEvent(new Event("resize"));
  frames.flush();
  assert.equal(root.dataset.keyboard, undefined);
});

const { contextOf, saveContext, savePerson, removePerson } = await vite.ssrLoadModule("/src/wizard/childContext.ts");
const { demoProfile, saveDemoCharacter } = await vite.ssrLoadModule("/src/api/demo.ts");
const { ChildProfileStep } = await vite.ssrLoadModule("/src/steps/ChildProfileStep.tsx");

test("Анкета показывает поведение и личные детали, прежние запреты не попадают в вопросы и счётчик", () => {
  const { profile } = contextOf({ context: { profile: { avoid: ["Смерть и утрата"], temperament: ["Любит движение"] } } });
  const render = (values) => renderToStaticMarkup(createElement(ChildProfileStep, { profile: values }));
  const html = render(profile);
  assert.doesNotMatch(html, /Смерть и утрата|Какие темы и сцены|Погони и опасности/);
  assert.match(html, /Любит движение/);
  assert.match(html, /Ответили на 1 из 6/);
  assert.match(html, /если сразу не получается/);
  assert.match(html, /Пропустить/);
  const updated = render({ ...profile, personal_detail: "А теперь ракета!", setbacks: ["Зовёт на помощь"] });
  assert.match(updated, /Ответили на 3 из 6/);
  assert.match(updated, /А теперь ракета!/);
  assert.match(updated, /aria-pressed="true"[^>]*>Зовёт на помощь/);
});

test("Анкетные шаги независимы, обязательное фото нового героя остаётся", () => {
  assert.deepEqual(bookFlow(true, true, true, true), ["hero", "photo", "child_profile", "near_people", "door", "own", "style", "confirm"]);
  assert.deepEqual(bookFlow(false, true, false, false), ["hero", "door", "own", "style", "confirm"]);
  assert.deepEqual(bookFlow(false, true, false, true), ["hero", "near_people", "door", "own", "style", "confirm"]);
  assert.equal(contextOf(null).profile_status, "unseen");
  assert.equal(contextOf(null).people_status, "unseen");
});

test("Демо сохраняет пропуск, профиль и близких при повторном входе; без согласия фото не обрабатывается", async (t) => {
  const storage = new Map();
  globalThis.window = { location: { search: "?demo" } };
  globalThis.localStorage = { getItem: (key) => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) };
  t.after(() => { delete globalThis.window; delete globalThis.localStorage; });
  saveDemoCharacter({ id: "child", name: "Маша", age: 5, photo_url: "hero-photo", looks: [] });
  await saveContext("child", "", { profile_status: "skipped" });
  let character = demoProfile().characters[0];
  assert.equal(character.context.profile_status, "skipped");
  assert.equal(character.context.people_status, "unseen");
  await saveContext("child", "", { profile: { ...contextOf(character).profile, interests: ["Космос"] }, profile_status: "completed" });
  const input = { role: "Мама", name: "Анна", description: "Носит очки", frequency: "daily", in_stories: true, photo_consent: false, remove_photo: true };
  // createImageBitmap is unavailable here: attempting to process this photo would fail.
  await savePerson("child", "person", "", input, new Blob(["not-an-image"]));
  character = demoProfile().characters[0];
  assert.equal(character.context.people[0].photo_url, null);
  assert.equal(character.context.people[0].name, "Анна");
  assert.deepEqual(character.context.profile.interests, ["Космос"]);
  await savePerson("child", "person", "", { ...input, in_stories: false }, null);
  assert.equal(demoProfile().characters[0].context.people.length, 1);
  assert.equal(demoProfile().characters[0].context.people[0].in_stories, false);
  await removePerson("child", "person", "");
  assert.equal(demoProfile().characters[0].context.people.length, 0);
});


const { wizardActions } = await vite.ssrLoadModule("/src/wizard/wizardActions.ts");
const { wizardGoBack } = await vite.ssrLoadModule("/src/wizard/wizardNav.ts");
const { useChildContext } = await vite.ssrLoadModule("/src/wizard/useChildContext.ts");

test("В профиле всегда три действия, повторное нажатие на вкладку не открывает создание", () => {
  for (const step of ["hero", "photo", "shop", "child_profile", "near_people", "door", "class", "own", "detail", "style", "confirm", "wait"]) {
    for (const store of [undefined, { video_balance: 0 }]) {
      const wizard = { panel: "profile", step, editor: step === "hero" ? {} : null, books: store ? [] : null,
        me: { user: {}, store }, openPanel() {} };
      const html = renderToStaticMarkup(createElement(WizardStage, { wizard: asWizard(wizard) }));
      assert.deepEqual([...html.matchAll(/<button[^>]*>(.*?)<\/button>/g)].map(m => m[1]),
        ["Подписка", "Поддержка", "Предложить улучшение"], step);
    }
  }
  let panel = "profile";
  const actions = wizardActions({ panel, booksReady: false, setPanelWait() {}, setPanel(next) { panel = next; } });
  actions.openPanel("profile");
  assert.equal(panel, "profile");
  actions.openPanel("subscription");
  assert.equal(panel, "subscription");
});

test("Подписка остаётся в профиле с кнопкой Назад независимо от черновика книги", () => {
  const child = { id: "m", name: "Мира" };
  const store = { prices: { subscription: 299000, single: 29900, book_3: 79900, book_5: 129900, book_10: 219900 }, subscriptions: [], singles: [], failed: [] };
  for (const step of ["hero", "shop", "confirm", "wait"]) {
    const wizard = { panel: "subscription", step, editing: step === "hero", showMenu: true,
      clientName: "Анна", savedCharacters: [child], me: { gift_available: true, books_balance: 2, store } };
    const dock = renderToStaticMarkup(createElement(WizardDock, wizard));
    assert.match(dock, /class="on" aria-label="Профиль"/);
    assert.match(dock, />Назад<\/button>/);
    assert.doesNotMatch(dock, /Отмена|Дальше|Создать книгу|class="on" aria-label="К книге"/);
    assert.equal(screenCopy(wizard).title, "Книга или подписка");
    const html = renderToStaticMarkup(createElement(WizardStage, { wizard: asWizard(wizard) }));
    assert.match(html, /Без подписки.*299 ₽.*Подписка на месяц.*2\s990 ₽/);
    const fresh = renderToStaticMarkup(createElement(WizardStage, { wizard: asWizard({ ...wizard, savedCharacters: [] }) }));
    assert.match(fresh, /1 книга.*3 книги.*5 книг.*10 книг.*Подписка на месяц.*30 книг/);
    const pack = renderToStaticMarkup(createElement(WizardStage, { wizard: asWizard({ ...wizard, bookProduct: "book_3" }) }));
    assert.match(pack, /799 ₽.*экономия 98 ₽.*Продолжить · 3 книги/);
    assert.doesNotMatch(fresh, /карандашом|Купить ·/);
    assert.doesNotMatch(html, /Мини-книга|Большая книга|Использовать 1 книгу|библиотеку/);
  }
});

test("После покупки одной книги на экране подписки остаются пакеты и переход на месяц", () => {
  const child = { id: "m", name: "Мира" };
  const store = { prices: { subscription: 299000, single: 29900, book_3: 79900, book_5: 129900, book_10: 219900 },
    subscriptions: [], singles: ["m"], book_counts: { m: 1 }, failed: [] };
  const wizard = { panel: "subscription", step: "hero", showMenu: true, clientName: "Анна",
    savedCharacters: [child], selectedCharacter: child, characterId: child.id, creating: false,
    editor: null, childContext: { editing: false }, me: { gift_available: false, books_balance: 0, store } };
  const html = renderToStaticMarkup(createElement(WizardStage, { wizard: asWizard(wizard) }));
  assert.match(html, /Доступно · 1 книга/);
  assert.match(html, /Выбрать тему/);
  assert.match(html, /Без подписки.*299 ₽.*Подписка на месяц.*2\s990 ₽/);
  assert.match(html, /Купленные книги остаются/);
  const checkout = renderToStaticMarkup(createElement(WizardStage, { wizard: asWizard({ ...wizard, plan: "single", bookProduct: "single" }) }));
  assert.match(checkout, /Одна книга · Мира/);
  assert.match(checkout, /Выберите тему и стиль после покупки/);
  assert.doesNotMatch(checkout, /Тарифы изменились/);
});

test("Обновление данных ребёнка сохраняет черновик до выхода из анкеты", async (t) => {
  const document = Object.assign(new EventTarget(), { nodeType: 9 });
  const container = Object.assign(new EventTarget(), { nodeType: 1, tagName: "DIV", ownerDocument: document });
  globalThis.window = { document, HTMLIFrameElement: class {} };
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  const root = createRoot(container);
  t.after(async () => {
    await act(() => root.unmount());
    delete globalThis.IS_REACT_ACT_ENVIRONMENT;
    delete globalThis.window;
  });
  let context;
  function Form({ character }) {
    context = useChildContext({ character, flow: ["hero", "child_profile"], setStep() {}, setError() {} });
    return null;
  }
  const child = { id: "1", context: { profile: { interests: ["Музыка"] } } };
  const render = (character) => act(() => root.render(createElement(Form, { character })));
  await render(child);
  await act(() => context.setProfile({ interests: ["Космос"] }));
  await render(structuredClone(child));
  assert.deepEqual(context.profile.interests, ["Космос"]);
  await act(() => context.back("child_profile"));
  assert.deepEqual(context.profile.interests, ["Музыка"]);
});

function contextBack(flow, step) {
  let context;
  let destination;
  function Harness() {
    context = useChildContext({ character: null, flow, initData: "demo", loading: false,
      setLoading() {}, setError() {}, setMe() {}, setStep: (next) => { destination = next; } });
    return null;
  }
  renderToStaticMarkup(createElement(Harness));
  context.back(step);
  return destination;
}

test("Назад проходит сохранённый маршрут, включая фото и заполненные анкеты", () => {
  const flow = bookFlow(true, false, true, true);
  assert.equal(contextBack(flow, "child_profile"), "photo");
  assert.equal(contextBack(flow, "near_people"), "child_profile");
  // Existing children may only need the close-people step.
  assert.equal(contextBack(bookFlow(false, false, false, true), "near_people"), "hero");
  for (const [step, expected] of [["photo", "hero"], ["door", "near_people"], ["class", "door"], ["detail", "class"], ["style", "detail"], ["confirm", "style"]]) {
    let destination;
    wizardGoBack({ flow, step, setStep: (next) => { destination = next; }, setError() {}, closeEditor() {}, cancelCreate() {} });
    assert.equal(destination, expected, step);
  }
  let destination;
  wizardGoBack({ flow: bookFlow(false, true), step: "style", setStep: (next) => { destination = next; }, setError() {}, closeEditor() {}, cancelCreate() {} });
  assert.equal(destination, "own");
});

test("Возврат к сохранённому фото не создаёт второго героя и не требует повторной загрузки", async () => {
  let destination;
  const errors = [];
  const hero = { creating: false, characterId: "saved", photo: null, photoRemoved: false,
    consent: true, childName: "Маша", childAge: "5" };
  const input = { hero, initData: "demo", me: { characters: [{ id: "saved", photo_url: "saved.jpg" }] },
    flow: bookFlow(true, false, true, true), step: "photo", setStep: (next) => { destination = next; },
    setError: (error) => errors.push(error), setLoading() { throw new Error("Unexpected upload"); } };
  await wizardActions(input).saveHero();
  assert.equal(destination, "child_profile");
  assert.deepEqual(errors, []);
  destination = null;
  await wizardActions({ ...input, hero: { ...hero, photoRemoved: true } }).saveHero();
  assert.equal(destination, null, "Removing the photo still blocks advancing");
});

test("Прогресс платной книги учитывает тему, историю и детали до стиля", () => {
  const journey = bookFlow(false, false, false, false, false);
  const steps = progressSteps(journey, journey, { store: true, showCreateForm: false, hasSaved: true, giftAvailable: false });
  assert.deepEqual(steps, ["door", "class", "detail", "style", "confirm"]);
  assert.equal(steps.indexOf("class") + 1, 2);
  const header = renderToStaticMarkup(createElement(WizardHeader, {
    title: "Выберите историю", lede: "", stepNumber: 2, stepCount: steps.length,
  }));
  assert.match(header, /Шаг <span class="step-index">2<\/span> из 5/);
  assert.match(header, /style="width:40%"/);
  assert.match(header, /meter-tip/);
});

test("Готовая карточка ведёт к иллюстрациям и показывает завязку без пустого примера", () => {
  const flow = bookFlow(false, false, false, false, true);
  assert.deepEqual(flow, ["hero", "door", "class", "style", "confirm"]);
  let destination;
  wizardGoBack({ flow, step: "style", setStep: (next) => { destination = next; }, setError() {}, closeEditor() {}, cancelCreate() {} });
  assert.equal(destination, "class");
  const html = confirm({ problem: "", premise: "У последнего вагона крошечная дверь." });
  assert.match(html, /У последнего вагона/);
  assert.doesNotMatch(html, /Ваш пример/);
  const old = contextOf({ context: { profile: { temperament: ["Любит движение"] } } });
  assert.deepEqual(old.profile.family_rituals, []);
  assert.deepEqual(old.profile.new_places, []);
  assert.deepEqual(old.profile.temperament, ["Любит движение"]);
});
