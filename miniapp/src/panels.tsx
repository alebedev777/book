import { countForm, voices } from "./counts";
import { useState } from "react";
import { openSupport, sendBook, sendSuggestion, type BookCard, type Me, type Referrals } from "./api";
import { WideComposeField } from "./WideComposeField";
import { explain, TELEGRAM_HINT } from "./wizard";
import { closeMiniApp, getInitData } from "./telegram";

function CopiedIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth="1.7" />
      <path d="M8 12.2 10.8 15 16 9.2" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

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

export function ReferralsPanel({ data, link }: { data: Referrals; link: string }) {
  const [copied, setCopied] = useState(false);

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

  const invited = data.invited;

  return (
    <div className={invited.length === 0 ? "panel invite-panel empty" : "panel invite-panel"}>
      <div className="invite-hero">
        <strong>{data.count}</strong>
        <span>оплатили по ссылке</span>
      </div>
      <div className="invite-scroll">
        {invited.length === 0 && <p className="quiet">Здесь появятся друзья после первой оплаты.</p>}
        <ul className="invite-list">
          {invited.map((person, index) => (
            <li key={`${person.first_name}-${person.username ?? index}`}>
              {person.photo_url ? (
                <img src={person.photo_url} alt="" />
              ) : (
                <span className="invite-avatar">{person.first_name.slice(0, 1).toUpperCase()}</span>
              )}
              <span className="invite-name">
                <strong>{person.first_name}</strong>
                {person.username ? <em>@{person.username}</em> : null}
              </span>
            </li>
          ))}
        </ul>
      </div>
      <button type="button" className="primary copy-link" onClick={() => void copyLink()} disabled={!link}>
        {copied ? <CopiedIcon /> : null}
        {copied ? "Ссылка скопирована" : "Скопировать ссылку"}
      </button>
      {!link && <p className="quiet">Ссылка пока недоступна. Попробуйте позже.</p>}
    </div>
  );
}

export function SupportButton({ initData, disabled }: { initData: string; disabled?: boolean }) {
  const [opening, setOpening] = useState(false);
  const [supportError, setSupportError] = useState<string | null>(null);
  async function openSupportChat() {
    if (opening) return;
    const sessionInit = initData || getInitData();
    if (!sessionInit) {
      setSupportError(TELEGRAM_HINT);
      return;
    }
    setOpening(true);
    setSupportError(null);
    try {
      await openSupport(sessionInit);
      closeMiniApp();
    } catch (reason) {
      setSupportError(explain(reason));
    } finally {
      setOpening(false);
    }
  }

  return <>
      <button type="button" className="ghost" disabled={disabled || opening} onClick={() => void openSupportChat()}>
        {opening ? "Открываем…" : "Поддержка"}
      </button>
      {supportError ? <p className="error">{supportError}</p> : null}
  </>;
}

export function ProfilePanel({
  me,
  generated,
  initData,
  onSuggest,
  onSubscription,
}: {
  me: Me | null;
  generated: number | undefined;
  initData: string;
  onSuggest: () => void;
  onSubscription: () => void;
}) {
  const name = me?.user.first_name || "Вы";
  const photo = me?.user.photo_url;
  const prepaid = Object.values(me?.store?.book_counts ?? {}).reduce((sum, n) => sum + n, 0);

  return (
    <div className="panel">
      <div className="profile-card">
        {photo ? <img src={photo} alt="" /> : <span>{name.slice(0, 1).toUpperCase()}</span>}
        <div>
          <strong>{name}</strong>
          {me?.user.username ? <em>@{me.user.username}</em> : null}
        </div>
      </div>
      <div className="stat-row">
        <div className="stat"><strong>{generated ?? "…"}</strong><span>{countForm(generated ?? 0, "готовая книга", "готовые книги", "готовых книг")}</span></div>
        {(me?.payments_enabled || prepaid > 0) && <div className="stat"><strong>{(me?.books_balance ?? 0) + prepaid}</strong><span>на балансе</span></div>}
        {me?.store && <div className="stat"><strong>{me.store.video_balance}</strong><span>{voices(me.store.video_balance)}</span></div>}
      </div>
      <button type="button" className="primary" onClick={onSubscription}>Подписка</button>
      <SupportButton initData={initData} />
      <button type="button" className="ghost" onClick={onSuggest}>
        Предложить улучшение
      </button>
    </div>
  );
}

export function SuggestPanel({
  text,
  setText,
  initData,
  onBack,
  onSent,
}: {
  initData: string;
  text: string;
  setText: (value: string) => void;
  onBack: () => void;
  onSent: () => void;
}) {
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const canSend = text.trim().length >= 2;

  async function submit() {
    if (!canSend || sending) return;
    setSending(true);
    setError(null);
    try {
      await sendSuggestion(initData, text.trim());
      setText("");
      onSent();
    } catch (reason) {
      setError(explain(reason));
      setSending(false);
    }
  }

  return (
    <div className="panel suggest-page">
      <WideComposeField
        className="client-text"
        maxLength={1000}
        id="suggestion"
        value={text}
        onChange={setText}
        autoFocus
        label="Предложение или проблема"
        placeholder="Что можно улучшить?"
        onSend={() => void submit()}
        sending={sending}
      />
      <div className="suggest-actions">
        <button type="button" className="primary" onClick={onBack}>
          Назад
        </button>
      </div>
      {error ? <p className="error">{error}</p> : null}
    </div>
  );
}
