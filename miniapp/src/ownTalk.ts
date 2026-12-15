import { startTransition, useRef, useState } from "react";
import { replyTheme, type ThemeChatMessage } from "./api";

export type ChatLine = { role: "user" | "assistant"; text: string };

export const GREETING =
  "Расскажите, что случилось. Я задам два-три коротких вопроса по вашей теме, чтобы собрать основу книги. «Дальше» заберёт в книгу всё, что вы написали.";
const MIN_MESSAGE = 2;

export function useOwnTalk() {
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
      const reply = await replyTheme(initData, payload);
      setLines([...next, { role: "assistant", text: reply || "Можно нажать «Дальше» — в книгу пойдёт ваш текст." }]);
    } catch (reason) {
      setLines(lines);
      setDraft(text);
      setError(reason instanceof Error ? reason.message : "Не получилось ответить.");
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  return { lines, draft, setDraft, busy, error, canNext, story, send, reset };
}
