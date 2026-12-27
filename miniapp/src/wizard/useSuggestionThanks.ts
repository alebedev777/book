import { startTransition, useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";
import type { Panel } from "../ui/WizardChrome";

const DEFAULT_THANKS_HOLD_MS = 4000;

export const SUGGESTION_THANKS_HOLD_MS = thanksHoldMs();

function thanksHoldMs(): number {
  const raw = import.meta.env.VITE_THANKS_HOLD_MS?.trim();
  if (!raw) return DEFAULT_THANKS_HOLD_MS;
  const parsed = Number(raw);
  if (!Number.isFinite(parsed) || parsed < 0) return DEFAULT_THANKS_HOLD_MS;
  return parsed;
}

export function useSuggestionThanks(setPanel: Dispatch<SetStateAction<Panel | null>>) {
  const [open, setOpen] = useState(false);
  const stageRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => {
      if (stageRef.current) stageRef.current.scrollTop = 0;
      startTransition(() => {
        setOpen(false);
        setPanel("profile");
      });
    }, SUGGESTION_THANKS_HOLD_MS);
    return () => window.clearTimeout(timer);
  }, [open, setPanel]);

  function show() {
    const active = document.activeElement;
    if (active instanceof HTMLElement) active.blur();
    startTransition(() => setOpen(true));
  }

  return { open, show, stageRef };
}
