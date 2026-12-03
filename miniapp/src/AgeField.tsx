function cleanAge(raw: string): string {
  const digits = raw.replace(/\D/g, "").slice(0, 2);
  if (!digits) return "";
  if (Number(digits) > 12) return digits.slice(0, 1);
  return digits;
}

export function AgeField({
  id,
  value,
  onChange,
}: {
  id: string;
  value: string;
  onChange: (next: string) => void;
}) {
  return (
    <div className="age-line">
      <label className="field-label" htmlFor={id}>
        Сколько лет
        <span>можно пропустить</span>
      </label>
      <input
        id={id}
        className="age-input"
        inputMode="numeric"
        enterKeyHint="done"
        autoComplete="off"
        placeholder="6"
        value={value}
        maxLength={2}
        onChange={(event) => onChange(cleanAge(event.target.value))}
        onFocus={(event) => event.currentTarget.scrollIntoView({ block: "center", behavior: "smooth" })}
      />
    </div>
  );
}

export function ChildFields({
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
    <>
      <label className="name-label" htmlFor={nameId}>
        Имя
      </label>
      <input
        id={nameId}
        className="name-input"
        value={name}
        placeholder="Имя"
        onChange={(event) => onName(event.target.value)}
        maxLength={80}
        autoComplete="off"
      />
      <AgeField id={ageId} value={age} onChange={onAge} />
    </>
  );
}
