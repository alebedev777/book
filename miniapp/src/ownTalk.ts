import { useState } from "react";
import { replyTheme, type ThemeChatMessage } from "./api";

export type ChatLine = { role: "user" | "assistant"; text: string };

const GREETING =
  "Напишите, что случилось. Я задам вопрос или предложу деталь. «Дальше» заберёт в книгу всё, что вы написали.";

export function useOwnTalk() {
  const [lines, setLines] = useState<ChatLine[]>([{ role: "assistant", text: GREETING }]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
    if (text.length < 1 || busy) return;
    const next = [...lines, { role: "user" as const, text }];
    setLines(next);
    setDraft("");
    setBusy(true);
    setError(null);
    const payload: ThemeChatMessage[] = next
      .filter((line) => line.text !== GREETING && line.text.trim())
      .map((line) => ({ role: line.role, content: line.text.trim() }));
    try {
      const reply = await replyTheme(initData, payload);
      setLines([...next, { role: "assistant", text: reply || "Можно нажать «Дальше» — в книгу пойдёт ваш текст." }]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не получилось ответить.");
    } finally {
      setBusy(false);
    }
  }

  return { lines, draft, setDraft, busy, error, canNext, story, send, reset };
}
