import { rub } from "./shop";

const sizes = { single: 1, book_3: 3, book_5: 5, book_10: 10 };
export type BookProduct = keyof typeof sizes;

export function bookLabel(n: number) {
  const end = n % 10;
  const word = n % 100 >= 11 && n % 100 <= 14 ? "книг" : end === 1 ? "книга" : end >= 2 && end <= 4 ? "книги" : "книг";
  return `${n} ${word}`;
}

export function packTitle(product: BookProduct) {
  return product === "single" ? "Одна книга" : bookLabel(sizes[product]);
}

function Spines({ count }: { count: number }) {
  const colors = ["#b75630", "#d9a14c", "#57847b", "#9d634c", "#849db2"];
  const width = Math.min(7, 42 / count);
  return <svg aria-hidden="true" viewBox="0 0 48 28" width="48" height="28">
    {Array.from({ length: count }, (_, i) => {
      const height = [24, 21, 25, 22][i % 4];
      return <g key={i} transform={`translate(${24 + (i - count / 2) * width} ${26 - height})`}>
        <rect width={width - 1} height={height} rx="1.3" fill={colors[i % colors.length]} />
        <path d={`M0 4h${width - 1} M0 ${height - 4}h${width - 1}`} stroke="#fff1d2" />
      </g>;
    })}
  </svg>;
}

export function BookPacks({ prices, product, select, proceed }: {
  prices: Record<string, number>; product: BookProduct; select: (key: BookProduct) => void; proceed: () => void;
}) {
  const count = sizes[product];
  const total = prices[product];
  const saving = prices.single * count - total;
  return <section className="shop-card book-packs">
    <div aria-live="polite"><strong>Без подписки</strong><b>{rub(total)}</b></div>
    <div role="group" aria-label="Количество книг">
      {(Object.keys(sizes) as BookProduct[]).filter(key => prices[key]).map(key =>
        <button key={key} type="button" aria-pressed={key === product} onClick={() => select(key)}>
          <Spines count={sizes[key]} />{bookLabel(sizes[key])}
        </button>)}
    </div>
    <small aria-live="polite">{count === 1 ? "Выберите тему и стиль иллюстраций" :
      `${total % count ? "≈ " : ""}${rub(total / count)} за книгу · ${saving > 0 ? "экономия " + rub(saving) : "один герой"}`}</small>
    <button className="primary" type="button" onClick={proceed}>Продолжить · {bookLabel(count)}</button>
  </section>;
}
