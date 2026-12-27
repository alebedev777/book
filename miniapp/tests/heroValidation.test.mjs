import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "vite";

const vite = await createServer({ root: new URL("..", import.meta.url).pathname, server: { middlewareMode: true } });
const { sanitizeAge, validAge, validName } = await vite.ssrLoadModule("/src/wizard/heroValidation.ts");

test("возраст сохраняет 13 и не считается допустимым", () => {
  assert.equal(sanitizeAge("13"), "13");
  assert.equal(validAge("13"), false);
  assert.equal(validAge("12"), true);
  assert.equal(validAge("1"), true);
});

test("имя требует букву", () => {
  assert.equal(validName("!!"), false);
  assert.equal(validName("Аня"), true);
  assert.equal(validName("O'Brien"), true);
});

await vite.close();