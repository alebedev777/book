import { useEffect, useId, useRef, useState } from "react";
import { WideComposeField } from "../ui/WideComposeField";
import { REGISTER_LABELS, type Register } from "../wizard/wizard";

export function DetailStep({
  compact = false,
  literalOnly,
  problem,
  hint,
  register,
  onProblem,
  onRegister,
  onSend,
  canSend,
}: {
  compact?: boolean;
  literalOnly?: boolean;
  problem: string;
  hint: string;
  register: Register;
  onProblem: (next: string) => void;
  onRegister: (next: Register) => void;
  onSend: () => void;
  canSend: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const [mounted, setMounted] = useState(false);
  const reveal = useRef<HTMLDivElement>(null);
  const contentId = useId();

  useEffect(() => {
    if (expanded || !mounted) return;
    let cancelled = false;
    const transitions = reveal.current?.getAnimations?.() ?? [];
    Promise.allSettled(transitions.map((animation) => animation.finished)).then(() => {
      if (!cancelled) setMounted(false);
    });
    return () => { cancelled = true; };
  }, [expanded, mounted]);

  const field = (
    <WideComposeField
      className={compact ? "card-input" : "client-text"}
      rows={compact ? 2 : 5}
      id="story-problem"
      value={problem}
      onChange={onProblem}
      placeholder={compact && literalOnly ? "Ваш ответ" : hint}
      maxLength={2000}
      label={compact ? undefined : "Какая деталь у вас своя?"}
      onSend={onSend}
      canSend={canSend}
      sendLabel="Дальше"
    />
  );
  const registerChoice = !literalOnly && (
    <div className="story-register">
      {!compact && <p className="field-label">Как рассказать историю?</p>}
      <div className="register" role="group" aria-label="Как рассказать историю">
        <button type="button" aria-pressed={register === "life"} className={register === "life" ? "on" : ""} onClick={() => onRegister("life")}>
          {REGISTER_LABELS.life}
        </button>
        <button type="button" aria-pressed={register === "wonder"} className={register === "wonder" ? "on" : ""} onClick={() => onRegister("wonder")}>
          {REGISTER_LABELS.wonder}
        </button>
      </div>
    </div>
  );

  if (compact) {
    return (
      <div className="card-detail">
        <button type="button" className="card-detail-toggle" aria-expanded={expanded} aria-controls={contentId}
          onClick={() => {
            if (!expanded) setMounted(true);
            setExpanded(!expanded);
          }}>
          {literalOnly ? (problem.trim() ? "Изменить ответ" : "Добавить ответ") : problem.trim() ? "Изменить свою деталь" : "Добавить свою деталь"}
        </button>
        <div ref={reveal} id={contentId} className="card-detail-reveal" inert={!expanded}>
          <div className="card-detail-clip">
            {mounted && <div className="card-detail-body">{registerChoice}{field}</div>}
          </div>
        </div>
      </div>
    );
  }
  return <div className="detail">{registerChoice}{field}</div>;
}
