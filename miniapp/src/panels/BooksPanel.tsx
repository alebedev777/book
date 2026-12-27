import { useState } from "react";
import { sendBook, type BookCard } from "../api/api";
import { explain } from "../wizard/wizard";

function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
}

export function BooksPanel({
  initData,
  books,
}: {
  initData: string;
  books: BookCard[];
}) {
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState<string | null>(null);
  const [sent, setSent] = useState<string | null>(null);

  async function deliver(book: BookCard) {
    if (!initData || sending) return;
    setSending(book.id);
    setSent(null);
    setError(null);
    try {
      await sendBook(book.id, initData);
      setSent(book.id);
    } catch (reason) {
      setError(explain(reason));
    } finally {
      setSending(null);
    }
  }

  return (
    <div className="panel">
      {!error && books.length === 0 && <p className="quiet">Здесь появится ваша первая книга.</p>}
      <div className="book-list">
        {books.map((book) => (
          <button key={book.id} type="button" className="book-row" onClick={() => void deliver(book)} disabled={sending === book.id}>
            {book.cover_url ? <img src={book.cover_url} alt="" /> : <span className="book-fallback" />}
            <span className="theme-text">
              <strong>{book.title}</strong>
              <em>
                {sending === book.id ? "Отправляем…" : sent === book.id ? "Отправили в чат" : formatDate(book.created_at)}
              </em>
            </span>
          </button>
        ))}
      </div>
      {error && <p className="error">{error}</p>}
    </div>
  );
}
