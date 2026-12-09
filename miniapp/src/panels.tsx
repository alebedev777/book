import { useEffect, useRef, useState } from "react";
import { sendBook, sendSuggestion, type BookCard, type Me, type Referrals } from "./api";
import { explain } from "./wizard";
import { openTelegramLink, tapHaptic } from "./telegram";
import { useVoiceNote } from "./useVoiceNote";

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
  loadError,
}: {
  initData: string;
  books: BookCard[];
  loadError: string | null;
}) {
  const [error, setError] = useState<string | null>(loadError);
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
      {books.length === 0 && <p className="quiet">Пока нет готовых книг.</p>}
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
        <span>позвали</span>
      </div>
      <div className="invite-scroll">
        {invited.length === 0 && <p className="quiet">Пока тут никого нет.</p>}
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
      {link ? <p className="link-line">{link}</p> : <p className="quiet">Ссылка появится, когда у бота будет имя.</p>}
    </div>
  );
}

export function ProfilePanel({
  me,
  generated,
  onSuggest,
}: {
  me: Me | null;
  generated: number;
  onSuggest: () => void;
}) {
  const support = me?.support_username?.replace(/^@/, "") || "";
  const name = me?.user.first_name || "Вы";
  const photo = me?.user.photo_url;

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
        <strong>{generated}</strong>
        <span>книг сгенерировано</span>
      </div>
      {me?.payments_enabled ? (
        <div className="stat">
          <strong>{me.books_balance}</strong>
          <span>на балансе</span>
        </div>
      ) : null}
      <button
        type="button"
        className="primary"
        onClick={() => {
          if (support) openTelegramLink(`https://t.me/${support}`);
        }}
      >
        Поддержка
      </button>
      <button type="button" className="ghost" onClick={onSuggest}>
        Написать предложение
      </button>
    </div>
  );
}

export function SuggestPanel({
  initData,
  onBack,
}: {
  initData: string;
  onBack: () => void;
}) {
  const [text, setText] = useState("");
  const fieldRef = useRef<HTMLTextAreaElement>(null);
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const voice = useVoiceNote();
  const canSend = (text.trim().length >= 2 || voice.blob) && !voice.recording;

  useEffect(() => {
    fieldRef.current?.focus({ preventScroll: true });
  }, []);

  async function submit() {
    if (!canSend || sending) return;
    setSending(true);
    setError(null);
    try {
      await sendSuggestion(initData, text.trim(), voice.blob);
      setSent(true);
      setText("");
      voice.clear();
    } catch (reason) {
      setError(explain(reason));
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="panel suggest-page">
      <textarea
        ref={fieldRef}
        id="suggestion"
        className="suggest-field"
        aria-label="Предложение"
        value={text}
        maxLength={1000}
        placeholder="Что улучшить — или запишите голосовое ниже"
        onChange={(event) => setText(event.target.value)}
      />
      {voice.supported ? (
        <div className="voice-note">
          {voice.blob && voice.previewUrl ? (
            <div className="voice-preview">
              <audio className="voice-player" controls preload="metadata" src={voice.previewUrl} />
              <button type="button" className="ghost voice-clear" onClick={voice.clear}>
                Удалить
              </button>
            </div>
          ) : (
            <button
              type="button"
              className={voice.recording ? "voice-mic recording" : "voice-mic"}
              onClick={() => {
                tapHaptic();
                void voice.toggle();
              }}
            >
              <MicIcon />
              <span>{voice.recording ? `Стоп · ${voice.formatSeconds(voice.seconds)}` : "Записать голосовое"}</span>
            </button>
          )}
        </div>
      ) : null}
      <div className="suggest-actions">
        <button type="button" className="back" onClick={onBack}>
          Назад
        </button>
        <button type="button" className="primary" disabled={!canSend || sending} onClick={() => void submit()}>
          {sending ? "Отправляем…" : "Отправить"}
        </button>
      </div>
      {sent ? <p className="quiet">Спасибо, мы прочитали.</p> : null}
      {voice.error ? <p className="error">{voice.error}</p> : null}
      {error ? <p className="error">{error}</p> : null}
    </div>
  );
}

function MicIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 14.5a3 3 0 0 0 3-3V7a3 3 0 1 0-6 0v4.5a3 3 0 0 0 3 3Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
      />
      <path d="M6.5 11.5v.5a5.5 5.5 0 0 0 11 0v-.5" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
      <path d="M12 17.5v3" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    </svg>
  );
}
