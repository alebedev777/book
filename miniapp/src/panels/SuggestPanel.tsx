import { useState } from "react";
import { sendSuggestion } from "../api/api";
import { WideComposeField } from "../ui/WideComposeField";
import { explain } from "../wizard/wizard";

export function SuggestPanel({
  text,
  setText,
  initData,
  onBack,
  onSent,
}: {
  initData: string;
  text: string;
  setText: (value: string) => void;
  onBack: () => void;
  onSent: () => void;
}) {
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const canSend = text.trim().length >= 2;

  async function submit() {
    if (!canSend || sending) return;
    setSending(true);
    setError(null);
    try {
      await sendSuggestion(initData, text.trim());
      setText("");
      onSent();
    } catch (reason) {
      setError(explain(reason));
      setSending(false);
    }
  }

  return (
    <div className="panel suggest-page">
      <WideComposeField
        className="client-text"
        maxLength={1000}
        id="suggestion"
        value={text}
        onChange={setText}
        autoFocus
        label="Предложение или проблема"
        placeholder="Что можно улучшить?"
        onSend={() => void submit()}
        sending={sending}
      />
      <div className="suggest-actions">
        <button type="button" className="primary" onClick={onBack}>
          Назад
        </button>
      </div>
      {error ? <p className="error">{error}</p> : null}
    </div>
  );
}
