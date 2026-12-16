import { StoryVoice } from "../StoryVoice";
import type { Register } from "../wizard";

export function DetailStep({
  problem,
  hint,
  register,
  onProblem,
  onRegister,
}: {
  problem: string;
  hint: string;
  register: Register;
  onProblem: (next: string) => void;
  onRegister: (next: Register) => void;
}) {
  return (
    <div className="detail">
      <StoryVoice value={problem} onChange={onProblem} placeholder={hint} />
      <p className="field-label">Как рассказать историю?</p>
      <div className="register">
        <button type="button" className={register === "life" ? "on" : ""} onClick={() => onRegister("life")}>
          Как в жизни
        </button>
        <button type="button" className={register === "wonder" ? "on" : ""} onClick={() => onRegister("wonder")}>
          Волшебство
        </button>
      </div>
    </div>
  );
}
