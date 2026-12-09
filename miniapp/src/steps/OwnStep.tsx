import { ClientText } from "../ClientText";

export function OwnStep({
  value,
  onChange,
}: {
  value: string;
  onChange: (next: string) => void;
}) {
  return (
    <div className="own-theme">
      <ClientText
        id="own-theme"
        value={value}
        onChange={onChange}
        maxLength={500}
        label="Своя тема"
        placeholder="О чём книга"
      />
    </div>
  );
}