import { useEffect, useState } from "react";
import {
  fetchBooks,
  fetchReferrals,
  sendBook,
  sendSuggestion,
  type BookCard,
  type Me,
  type Referrals,
} from "./api";
import { explain } from "./wizard";
import { openTelegramLink } from "./telegram";

function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
}

export function BooksPanel({ initData }: { initData: string }) {
  const [books, setBooks] = useState<BookCard[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState<string | null>(null);
  const [sent, setSent] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchBooks(initData)
      .then((next) => {
        if (!cancelled) setBooks(next);
      })
      .catch((reason) => {
        if (!cancelled) setError(explain(reason));
      });
    return () => {
      cancelled = true;
    };
  }, [initData]);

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

  if (!books && !error) return <p className="quiet">Загружаем книги…</p>;
  if (error && !books) return <p className="error">{error}</p>;

  return (
    <div className="panel">
      {books && books.length === 0 && <p className="quiet">Пока нет готовых книг.</p>}
      <div className="book-list">
        {books?.map((book) => (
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
      {error && books && <p className="error">{error}</p>}
    </div>
  );
}

export function ReferralsPanel({ initData, link }: { initData: string; link: string }) {
  const [data, setData] = useState<Referrals | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchReferrals(initData)
      .then((next) => {
        if (!cancelled) setData(next);
      })
      .catch((reason) => {
        if (!cancelled) setError(explain(reason));
      });
    return () => {
      cancelled = true;
    };
  }, [initData]);

  async function copyLink() {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link);
    } catch {
      const field = document.createElement("textarea");
      field.value = link;
      field.setAttribute("readonly", "true");
      document.body.appendChild(field);
      field.select();
      document.execCommand("copy");
      field.remove();
    }
    setCopied(true);
  }

  if (!data && !error) return <p className="quiet">Загружаем приглашения…</p>;
  if (!data) return <p className="error">{error}</p>;

  const invited = data.invited;

  return (
    <div className="panel">
      <div className="invite-hero">
        <strong>{data.count}</strong>
        <span>позвали</span>
      </div>
      {invited.length > 0 && (
        <div className="invite-faces" aria-hidden="true">
          {invited.slice(0, 8).map((person, index) =>
            person.photo_url ? (
              <img key={`${person.first_name}-${index}`} src={person.photo_url} alt="" />
            ) : (
              <span key={`${person.first_name}-${index}`}>{person.first_name.slice(0, 1).toUpperCase()}</span>
            ),
          )}
        </div>
      )}
      {invited.length === 0 && <p className="quiet">Пока никого не позвали.</p>}
      <ul className="invite-list">
        {invited.map((person, index) => (
          <li key={`${person.first_name}-${index}`}>
            {person.photo_url ? <img src={person.photo_url} alt="" /> : <span>{person.first_name.slice(0, 1).toUpperCase()}</span>}
            <strong>{person.first_name}</strong>
            <em>{person.paid ? "Оплатил" : "Ещё не оплатил"}</em>
          </li>
        ))}
      </ul>
      <button type="button" className="primary" onClick={() => void copyLink()} disabled={!link}>
        {copied ? "Ссылка скопирована" : "Скопировать ссылку"}
      </button>
      {link ? <p className="link-line">{link}</p> : <p className="quiet">Ссылка появится, когда у бота будет имя.</p>}
    </div>
  );
}

export function ProfilePanel({ initData, me }: { initData: string; me: Me | null }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [generated, setGenerated] = useState<number | null>(null);
  const support = me?.support_username?.replace(/^@/, "") || "";
  const name = me?.user.first_name || "Вы";
  const photo = me?.user.photo_url;

  useEffect(() => {
    let cancelled = false;
    fetchBooks(initData)
      .then((books) => {
        if (!cancelled) setGenerated(books.length);
      })
      .catch(() => {
        if (!cancelled) setGenerated(0);
      });
    return () => {
      cancelled = true;
    };
  }, [initData]);

  async function submit() {
    if (text.trim().length < 2 || sending) return;
    setSending(true);
    setError(null);
    try {
      await sendSuggestion(initData, text.trim());
      setSent(true);
      setText("");
      setOpen(false);
    } catch (reason) {
      setError(explain(reason));
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="panel">
      <div className="profile-card">
        {photo ? <img src={photo} alt="" /> : <span>{name.slice(0, 1).toUpperCase()}</span>}
        <div>
          <strong>{name}</strong>
          {me?.user.username ? <em>@{me.user.username}</em> : null}
        </div>
      </div>
      <div className="stat">
        <strong>{generated ?? "—"}</strong>
        <span>книг сгенерировано</span>
      </div>
      {me?.payments_enabled ? (
        <div className="stat">
          <strong>{me.books_balance}</strong>
          <span>на балансе</span>
        </div>
      ) : null}
      {support ? (
        <button type="button" className="primary" onClick={() => openTelegramLink(`https://t.me/${support}`)}>
          Поддержка
        </button>
      ) : null}
      <div className={open ? "suggest-switch open" : "suggest-switch"}>
        <div className="suggest-button">
          <button type="button" className="ghost" tabIndex={open ? -1 : 0} onClick={() => setOpen(true)}>
            Написать предложение
          </button>
        </div>
        <div className="suggest">
          <label className="field-label" htmlFor="suggestion">
            Предложение
          </label>
          <textarea
            id="suggestion"
            value={text}
            maxLength={1000}
            placeholder="Что улучшить"
            onChange={(event) => setText(event.target.value)}
          />
          <div className="suggest-actions">
            <button type="button" className="back" onClick={() => setOpen(false)}>
              Закрыть
            </button>
            <button type="button" className="primary" disabled={text.trim().length < 2 || sending} onClick={() => void submit()}>
              {sending ? "Отправляем…" : "Отправить"}
            </button>
          </div>
        </div>
      </div>
      {sent && !open ? <p className="quiet">Спасибо, мы прочитали.</p> : null}
      {error ? <p className="error">{error}</p> : null}
    </div>
  );
}
