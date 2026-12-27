import { sanitizeAge, validAge, validName } from "../wizard/heroValidation";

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
  const invalidName = Boolean(name) && !validName(name);
  const invalidAge = Boolean(age) && !validAge(age);
  return (
    <div className="hero-form">
      <label className="hero-form__label" htmlFor={nameId}>
        Имя
      </label>
      <input
        id={nameId}
        className="hero-form__name"
        aria-invalid={invalidName}
        aria-describedby={invalidName ? nameId + "-error" : undefined}
        value={name}
        placeholder="Имя"
        enterKeyHint="next"
        autoComplete="off"
        maxLength={80}
        onPointerDown={(event) => {
          event.preventDefault();
          event.currentTarget.focus({ preventScroll: true });
        }}
        onChange={(event) => onName(event.target.value)}
      />
      {invalidName && <small id={nameId + "-error"} className="error">Введите хотя бы два символа, включая букву.</small>}
      <div className="hero-form__age">
        <label className="hero-form__age-label" htmlFor={ageId}>
          Возраст
          <span>от 1 до 12 лет</span>
        </label>
        <input
          id={ageId}
          className="hero-form__age-input"
          inputMode="numeric"
          enterKeyHint="go"
          autoComplete="off"
          placeholder="6"
          value={age}
          aria-invalid={invalidAge}
          aria-describedby={invalidAge ? ageId + "-error" : undefined}
          onPointerDown={(event) => {
            event.preventDefault();
            event.currentTarget.focus({ preventScroll: true });
          }}
          onChange={(event) => onAge(sanitizeAge(event.target.value))}
        />
      </div>
      {invalidAge && <small id={ageId + "-error"} className="error">Укажите возраст от 1 до 12 лет.</small>}
    </div>
  );
}
