import { API } from "../api/api";
import { errorDetail, readJson } from "../api/http";

export function rub(minor: number) {
  return (minor / 100).toLocaleString("ru-RU", { maximumFractionDigits: 2 }) + " ₽";
}

export async function post<T>(path: string, initData: string, fields: Record<string, string | string[]> = {}): Promise<T> {
  const body = new URLSearchParams({ init_data: initData });
  Object.entries(fields).forEach(([key, value]) => {
    for (const item of Array.isArray(value) ? value : [value]) body.append(key, item);
  });
  const result = await fetch(`${API}/api/${path}`, { method: "POST", body });
  const data = await readJson(result);
  if (!result.ok || data == null) {
    throw new Error(errorDetail(data, "Проверьте поля и попробуйте ещё раз."));
  }
  return data as T;
}
