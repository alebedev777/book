import { useState } from "react";
import { openSupport } from "../api/api";
import { explain, TELEGRAM_HINT } from "../wizard/wizard";
import { closeMiniApp, getInitData } from "../lib/telegram";

export function SupportButton({ initData, disabled }: { initData: string; disabled?: boolean }) {
  const [opening, setOpening] = useState(false);
  const [supportError, setSupportError] = useState<string | null>(null);
  async function openSupportChat() {
    if (opening) return;
    const sessionInit = initData || getInitData();
    if (!sessionInit) {
      setSupportError(TELEGRAM_HINT);
      return;
    }
    setOpening(true);
    setSupportError(null);
    try {
      await openSupport(sessionInit);
      closeMiniApp();
    } catch (reason) {
      setSupportError(explain(reason));
    } finally {
      setOpening(false);
    }
  }

  return <>
      <button type="button" className="ghost" disabled={disabled || opening} onClick={() => void openSupportChat()}>
        {opening ? "Открываем…" : "Поддержка"}
      </button>
      {supportError ? <p className="error">{supportError}</p> : null}
  </>;
}
