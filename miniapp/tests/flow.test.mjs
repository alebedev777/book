import assert from "node:assert/strict";
import { after, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const vite = await createServer({
  server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { noDiscovery: true },
});
after(() => vite.close());
const { withCharacter, explain } = await vite.ssrLoadModule("/src/wizard.ts");
const { screenCopy } = await vite.ssrLoadModule("/src/screenCopy.ts");
const { ConfirmStep } = await vite.ssrLoadModule("/src/steps/ConfirmStep.tsx");
const { WaitStep } = await vite.ssrLoadModule("/src/steps/WaitStep.tsx");
const { bindViewport } = await vite.ssrLoadModule("/src/telegram.ts");

const props = {
  childName: "Лена", childAge: "4", classTitle: "Новый сад",
  problem: "Не хочет расставаться утром", registerLabel: "Как в жизни",
  styleTitle: "Аниме", paymentsEnabled: true, creditsLeft: true,
};
const confirm = (extra) => renderToStaticMarkup(createElement(ConfirmStep, { ...props, ...extra }));

test("Добавление ребёнка сохраняет подарок при нулевом балансе", () => {
  const profile = { characters: [], books_balance: 0, gift_available: true, payments_enabled: true };
  const me = withCharacter(profile, { id: 1 });
  assert.deepEqual(me, { ...profile, characters: [{ id: 1 }] });
  const html = confirm({ me });
  assert.match(html, /Мини-книга/);
  assert.doesNotMatch(html, /Спишем|Баланс|Дверь/);
  assert.match(html, /Лена, 4 года/);
  assert.ok(html.includes(props.problem) && html.indexOf(props.problem) < html.indexOf("cover-art"));
});

test("Своя тема показывает слова родителя без полей готовой темы", () => {
  const html = confirm({ ownTheme: true, classTitle: "Своя тема" });
  assert.ok(html.includes(props.problem));
  assert.doesNotMatch(html, /Своя тема|Как в жизни|Дверь/);
  assert.match(html, /Спишем одну книгу/);
  assert.match(confirm({ creditsLeft: false }), /«Баланс»/);
});

test("При сбое нет обещания PDF, технических деталей и индикатора прогресса", () => {
  const copy = screenCopy({ step: "wait", orderStatus: "failed" });
  const html = renderToStaticMarkup(createElement(WaitStep, {
    order: { status: "failed", error_message: "INTERNAL_ERROR" },
  }));
  assert.match(copy.title, /Не удалось/);
  assert.match(html, /Начать заново/);
  assert.doesNotMatch(copy.lede + html + explain(new Error("INTERNAL_ERROR")), /PDF|INTERNAL_ERROR|progress/);
});

test("Фокус без экранной клавиатуры не скрывает навигацию", (t) => {
  const viewport = Object.assign(new EventTarget(), { height: 800, offsetTop: 0 });
  const root = { style: { setProperty() {} }, dataset: {}, removeAttribute() { delete this.dataset.keyboard; } };
  globalThis.HTMLTextAreaElement = class {};
  globalThis.window = { visualViewport: viewport, innerHeight: 800, scrollTo() {}, clearTimeout };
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
  viewport.height = 460;
  viewport.dispatchEvent(new Event("resize"));
  assert.equal(root.dataset.keyboard, "open");
  viewport.height = 800;
  viewport.dispatchEvent(new Event("resize"));
  assert.equal(root.dataset.keyboard, undefined);
  unbind();
});

const { bookFlow } = await vite.ssrLoadModule("/src/wizard.ts");
const { contextOf, saveContext, savePerson, removePerson } = await vite.ssrLoadModule("/src/childContext.ts");
const { demoProfile, saveDemoCharacter } = await vite.ssrLoadModule("/src/demo.ts");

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
