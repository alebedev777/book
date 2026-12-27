import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

test("Своя история открывает оба списка, а готовая карточка раскрывается без длинной завязки", async (t) => {
  const vite = await createServer({
    server: { middlewareMode: true, hmr: false, ws: false, watch: null },
    optimizeDeps: { noDiscovery: true },
  });
  t.after(() => vite.close());
  const { WizardStage } = await vite.ssrLoadModule("/src/wizard/WizardStage.tsx");
  const { LOCAL_DOORS } = await vite.ssrLoadModule("/src/api/catalog.ts");
  const { asWizard } = await import("./wizardFixture.mjs");
  const render = (state) => renderToStaticMarkup(createElement(WizardStage, { wizard: asWizard({
    panel: null, whoCustom: "", sceneCustom: "", problem: "", register: "life", ...state,
  }) }));
  const catalog = render({ step: "door", doors: LOCAL_DOORS });
  assert.ok(catalog.includes("<strong>Своя история</strong>"));
  assert.ok(catalog.indexOf("Своя история") < catalog.indexOf(LOCAL_DOORS[0].title_ru));
  for (const door of LOCAL_DOORS) {
    const custom = render({ step: "class", door, classId: "own" });
    assert.ok(custom.indexOf("Своя история") < custom.indexOf(door.classes[0].title_ru));
    assert.match(custom, /id="section-story"/);
    assert.match(custom, /Записать голосом/);
    const filled = render({ step: "class", door, classId: "own", problem: "Летим к звёздам",
      canAdvance: true, goNext() {} });
    assert.match(filled, /aria-label="Дальше"/);
    assert.doesNotMatch(filled, /Записать голосом/);
  }
  const door = LOCAL_DOORS.find((item) => item.id === "home");
  const storyClass = door.classes.find((item) => item.id === "toy-homes");
  const card = render({ step: "class", door, storyClass, classId: storyClass.id });
  assert.match(card, /Добавить свою деталь/);
  assert.ok(!card.includes(storyClass.promise));
  assert.doesNotMatch(card, /<textarea/);
});
