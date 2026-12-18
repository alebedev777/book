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
const { bindViewport, releaseKeyboard } = await vite.ssrLoadModule("/src/telegram.ts");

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

test("Поле прячет навигацию, а смена шага возвращает её до закрытия клавиатуры", (t) => {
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
  assert.equal(root.dataset.keyboard, "open");
  viewport.height = 460;
  viewport.dispatchEvent(new Event("resize"));
  assert.equal(root.dataset.keyboard, "open");
  releaseKeyboard();
  assert.equal(root.dataset.keyboard, undefined);
  viewport.dispatchEvent(new Event("resize"));
  assert.equal(root.dataset.keyboard, undefined);
  document.activeElement = null;
  viewport.height = 800;
  viewport.dispatchEvent(new Event("resize"));
  assert.equal(root.dataset.keyboard, undefined);
  unbind();
});
