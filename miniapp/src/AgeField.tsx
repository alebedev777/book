import type { FocusEvent } from "react";

function cleanAge(raw: string): string {
  const digits = raw.replace(/\D/g, "").slice(0, 2);
  if (!digits) return "";
  if (Number(digits) > 12) return digits.slice(0, 1);
  return digits;
}

function pinStage(event: FocusEvent<HTMLInputElement>) {
  const stage = event.currentTarget.closest(".stage");
  const reset = () => {
    if (stage instanceof HTMLElement) stage.scrollTop = 0;
    window.scrollTo(0, 0);
    document.documentElement.scrollTop = 0;
    document.body.scrollTop = 0;
  };
  reset();
  window.requestAnimationFrame(reset);
  window.setTimeout(reset, 60);
  window.setTimeout(reset, 280);
}

export function HeroChildForm({
  nameId,
  ageId,
  name,
  age,
  onName,
  onAge,
}: {
  nameId: string;
  ageId: string;
  name: string;
  age: string;
  onName: (next: string) => void;
  onAge: (next: string) => void;
}) {
  return (
    <div className="hero-form">
      <label className="hero-form__label" htmlFor={nameId}>
        Имя
      </label>
      <input
        id={nameId}
        className="hero-form__name"
        value={name}
        placeholder="Имя"
        enterKeyHint="next"
        autoComplete="off"
        maxLength={80}
        onPointerDown={(event) => {
          event.preventDefault();
          event.currentTarget.focus({ preventScroll: true });
        }}
        onFocus={pinStage}
        onChange={(event) => onName(event.target.value)}
      />
      <div className="hero-form__age">
        <label className="hero-form__age-label" htmlFor={ageId}>
          Сколько лет
          <span>можно пропустить</span>
        </label>
        <input
          id={ageId}
          className="hero-form__age-input"
          inputMode="numeric"
          enterKeyHint="go"
          autoComplete="off"
          placeholder="6"
          value={age}
          maxLength={2}
          onPointerDown={(event) => {
            event.preventDefault();
            event.currentTarget.focus({ preventScroll: true });
          }}
          onFocus={pinStage}
          onChange={(event) => onAge(cleanAge(event.target.value))}
        />
      </div>
    </div>
  );
}