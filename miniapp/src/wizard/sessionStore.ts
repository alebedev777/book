export function sessionJson<T>(key: string, fallback: T): T {
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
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
