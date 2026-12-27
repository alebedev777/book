import { explain } from "./wizard";
import { startTransition, useRef, useState } from "react";
import { replyTheme, type ThemeChatMessage } from "../api/api";
import type { BookSource } from "../api/orderForm";

export type ChatLine = { role: "user" | "assistant"; text: string };

export const GREETING =
  "О чём сочиним? Можно назвать любимую игру, семейный момент или случай, о котором хочется поговорить. Напишите или надиктуйте, затем нажмите «Дальше».";
const MIN_MESSAGE = 2;

export function useOwnTalk(source: BookSource) {
  const [lines, setLines] = useState<ChatLine[]>([{ role: "assistant", text: GREETING }]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sending = useRef(false);

  function story() {
    const said = lines.filter((line) => line.role === "user").map((line) => line.text.trim());
    const pending = draft.trim();
    if (pending.length >= 2) said.push(pending);
    return said.filter(Boolean).join("\n\n");
  }

  const canNext = story().trim().length >= 2;

  function reset() {
    setLines([{ role: "assistant", text: GREETING }]);
    setDraft("");
    setBusy(false);
    setError(null);
  }

  async function send(initData: string) {
    const text = draft.trim();
    if (text.length < MIN_MESSAGE || busy || sending.current) return;
    sending.current = true;
    const next = [
      ...lines.filter((line) => line.text !== GREETING),
      { role: "user" as const, text },
    ];
    startTransition(() => {
      setLines(next);
      setDraft("");
      setBusy(true);
      setError(null);
    });
    const payload: ThemeChatMessage[] = next
      .filter((line) => line.text !== GREETING && line.text.trim())
      .map((line) => ({ role: line.role, content: line.text.trim() }));
    try {
      const reply = await replyTheme(initData, payload, source);
      setLines([...next, { role: "assistant", text: reply || "Можно переходить к иллюстрациям." }]);
    } catch (reason) {
      setLines(lines);
      setDraft(text);
      setError(explain(reason));
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  return { lines, draft, setDraft, busy, error, canNext, story, send, reset };
}
