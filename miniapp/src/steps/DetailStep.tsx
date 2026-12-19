import { WideComposeField } from "../WideComposeField";
import type { Register } from "../wizard";

export function DetailStep({
  literalOnly,
  problem,
  hint,
  register,
  onProblem,
  onRegister,
  onSend,
}: {
  literalOnly?: boolean;
  problem: string;
  hint: string;
  register: Register;
  onProblem: (next: string) => void;
  onRegister: (next: Register) => void;
  onSend?: () => void;
}) {
  return (
    <div className="detail">
      {!literalOnly && <div className="story-register">
        <p className="field-label">Как рассказать историю?</p>
        <div className="register">
          <button type="button" className={register === "life" ? "on" : ""} onClick={() => onRegister("life")}>
            Как в жизни
          </button>
          <button type="button" className={register === "wonder" ? "on" : ""} onClick={() => onRegister("wonder")}>
            Волшебство
          </button>
        </div>
      </div>}
      <WideComposeField
        className="client-text"
        id="story-problem"
        value={problem}
        onChange={onProblem}
        placeholder={hint}
        maxLength={2000}
        label="Какая деталь у вас своя?"
        onSend={onSend}
      />
    </div>
  );
}
