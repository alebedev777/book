export function sanitizeAge(value: string) {
  return value.replace(/\D/g, "").slice(0, 2);
}

export function validAge(value: string) {
  const digits = sanitizeAge(value);
  return /^\d{1,2}$/.test(digits) && Number(digits) >= 1 && Number(digits) <= 12;
}

export function validName(value: string) {
  const trimmed = value.trim();
  return [...trimmed].length >= 2 && /\p{L}/u.test(trimmed);
}
