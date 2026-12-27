const rules = new Intl.PluralRules("ru");

export function countForm(count: number, one: string, few: string, many: string) {
  switch (rules.select(count)) {
    case "one": return one;
    case "few": return few;
    default: return many;
  }
}

export function voices(count: number) {
  return countForm(count, "озвучка", "озвучки", "озвучек");
}

export function voiceOutcome(balance: number, selected: number, pack: number) {
  const left = balance + pack - selected;
  if (left < 0) return `Не хватит ${-left} ${countForm(-left, "озвучки", "озвучек", "озвучек")}`;
  if (!left) return "Хватит ровно на выбранные книги";
  return `Останется ${left} ${voices(left)}`;
}
