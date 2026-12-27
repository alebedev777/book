function sameShape<T>(value: unknown, fallback: T): value is T {
  if (typeof fallback === "string") return typeof value === "string";
  if (typeof fallback === "number") return typeof value === "number";
  if (Array.isArray(fallback)) return Array.isArray(value) && value.every((item) => typeof item === "string");
  return false;
}

export function sessionJson<T>(key: string, fallback: T): T {
  try {
    const raw = sessionStorage.getItem(key);
    if (!raw) return fallback;
    const parsed: unknown = JSON.parse(raw);
    return sameShape(parsed, fallback) ? parsed : fallback;
  } catch {
    return fallback;
  }
}

export function searchParams(): URLSearchParams {
  return new URLSearchParams(location.search);
}

export function initialPanel(): "books" | null {
  return /[?&](print|video|books)=/.test(location.search) ? "books" : null;
}

export function initialShopRequested(): boolean {
  return searchParams().has("shop");
}

export function initialPickedBooks(): string[] {
  const fromUrl = searchParams().getAll("video");
  return fromUrl.length ? fromUrl : sessionJson<string[]>("miniapp-picked-books", []);
}

export function initialPrintId(): string | null {
  return searchParams().get("print");
}
