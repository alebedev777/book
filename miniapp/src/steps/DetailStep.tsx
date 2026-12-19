import { useState } from "react";
import { WideComposeField } from "../WideComposeField";
import type { Register } from "../wizard";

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
  const field = (
    <WideComposeField
      className={compact ? "card-input" : "client-text"}
      rows={compact ? 2 : 5}
      id="story-problem"
      value={problem}
      onChange={onProblem}
      placeholder={hint}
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
          Как в жизни
        </button>
        <button type="button" aria-pressed={register === "wonder"} className={register === "wonder" ? "on" : ""} onClick={() => onRegister("wonder")}>
          Волшебство
        </button>
      </div>
    </div>
  );

  if (compact) {
    return (
      <details className="card-detail" onToggle={(event) => setExpanded(event.currentTarget.open)}>
        <summary>{problem.trim() ? "Изменить свою деталь" : literalOnly ? "Какие слова уже слышал ребёнок?" : "Добавить свою деталь"}</summary>
        {expanded && (
          <div className="card-detail-reveal">
            <div className="card-detail-clip">
              <div className="card-detail-body">{registerChoice}{field}</div>
            </div>
          </div>
        )}
      </details>
    );
  }
  return <div className="detail">{registerChoice}{field}</div>;
}
