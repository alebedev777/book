type Props = {
  checked: boolean;
  onChange: (v: boolean) => void;
};

export function ConsentCheckbox({ checked, onChange }: Props) {
  return (
    <label className="consent">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      Я — родитель или законный представитель и даю согласие на обработку фото ребёнка только для
      создания иллюстраций. Фото передаётся только сервису иллюстраций по моему запросу.
      Фото удаляется через 30 дней.
    </label>
  );
}