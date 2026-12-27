import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "vite";

const vite = await createServer({ root: new URL("..", import.meta.url).pathname, server: { middlewareMode: true } });
const { countForm, voices } = await vite.ssrLoadModule("/src/lib/counts.ts");

test("склонение готовых книг и озвучек", () => {
  const books = (n) => countForm(n, "готовая книга", "готовые книги", "готовых книг");
  assert.equal(books(1), "готовая книга");
  assert.equal(books(2), "готовые книги");
  assert.equal(books(5), "готовых книг");
  assert.equal(voices(1), "озвучка");
  assert.equal(voices(2), "озвучки");
  assert.equal(voices(5), "озвучек");
});

await vite.close();