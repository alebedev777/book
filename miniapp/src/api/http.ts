export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

export function errorDetail(body: unknown, fallback: string): string {
  if (!isRecord(body) || typeof body.detail !== "string" || !body.detail) return fallback;
  return body.detail;
}

export async function throwHttpError(response: Response, fallback: string): Promise<never> {
  throw new Error(errorDetail(await readJson(response), fallback));
}
