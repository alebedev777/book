import { useEffect, useRef, ViewTransition } from "react";

export function SuggestionThanks({ open }: { open: boolean }) {
  if (!open) return null;
  return (
    <ViewTransition enter="thanks-in" exit="thanks-out" default="none">
      <ThanksScreen />
    </ViewTransition>
  );
}

function ThanksScreen() {
  const title = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    title.current?.focus();
  }, []);

  return (
    <div className="thanks-screen" role="status" aria-live="polite">
      <span className="thanks-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24">
          <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth="1.7" />
          <path
            d="M8 12.2 10.8 15 16 9.2"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.7"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </span>
      <h1 tabIndex={-1} ref={title}>
        Спасибо
      </h1>
      <p>Мы прочитаем ваше предложение.</p>
      <p className="thanks-next">и обязательно к вам вернемся.</p>
    </div>
  );
}
