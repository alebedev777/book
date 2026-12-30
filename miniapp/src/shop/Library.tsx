import { voiceOutcome, voices } from "../lib/counts";
import { useLayoutEffect, useRef, useState } from "react";
import { Buy } from "./Buy";
import { sendBook, type BookCard } from "../api/api";
import type { Store } from "../api/apiTypes";
import type { LibraryWizard } from "../wizard/useBookWizard";
import { post, rub } from "./shop";
import { explain } from "../wizard/wizard";

const params = new URLSearchParams(globalThis.location?.search);

export function Library({ wizard }: { wizard: LibraryWizard }) {
  const { session, library, chrome } = wizard;
  const store = session.me?.store;
  const books = [...(session.books ?? [])];
  const focused = params.get("video");
  if (focused) books.sort((a, b) => Number(b.id === focused) - Number(a.id === focused));
  const { pickedBooks: picked, setPickedBooks: setPicked, printBook, setPrinting, setVoicePack: setPack } = library;
  const listTop = useRef(0);
  useLayoutEffect(() => {
    if (!chrome.stageRef.current) return;
    if (printBook) {
      requestAnimationFrame(() => {
        if (chrome.stageRef.current) chrome.stageRef.current.scrollTop = 0;
      });
    } else {
      chrome.stageRef.current.scrollTop = listTop.current;
    }
  }, [printBook?.id, chrome.stageRef]);
  const [messageBook, setMessageBook] = useState<string>();
  const [printPdfSent, setPrintPdfSent] = useState<Set<string>>(() => new Set());
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  if (!store) return <p className="quiet">Не удалось загрузить библиотеку. Откройте её ещё раз.</p>;
  const currentStore: Store = store;
  const remaining = currentStore.video_balance;
  const packs = [1, 5, 10].filter(n => currentStore.prices[`video_${n}`]);
  const canSelect = currentStore.video_enabled && (remaining > 0 || packs.length > 0);
  const selected = books.filter(book => picked.includes(book.id) && !book.video_state).map(book => book.id);
  const pack = packs.includes(library.voicePack) ? library.voicePack : 0;
  async function run(task: () => Promise<string>, bookId?: string, onSuccess?: () => void) {
    if (busy) return;
    setMessageBook(bookId);
    setError("");
    setMessage("");
    setBusy(true);
    try {
      setMessage(await task());
      onSuccess?.();
    }
    catch (reason) { setError(explain(reason)); }
    finally {
      setBusy(false);
      if (bookId) {
        requestAnimationFrame(() => {
          document.getElementById(`book-status-${bookId}`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
        });
      }
    }
  }
  function video(ids: string[]) {
    void run(async () => {
      const result = await post<{ balance: number }>("videos", session.initData, { books: ids });
      session.updateStore({ ...currentStore, video_balance: result.balance });
      setPicked([]);
      chrome.stageRef.current?.scrollTo(0, 0);
      void session.refreshBooks();
      return "Готовим видео. Пришлём в чат Telegram.";
    });
  }
  if (printBook) return <PrintForm book={printBook} initData={session.initData} close={() => setPrinting(null)} />;
  return <section className="family">
    {canSelect && books.length > 0 && <div className="shop-card">
      <strong>Видео с озвучкой · осталось {remaining}</strong>
      <small>Покупается отдельно. Отметьте любимые книги, когда захотите их озвучить.</small>
      <div className="packs">{packs.map(n => {
        const price = currentStore.prices[`video_${n}`];
        return price && <button key={n} aria-pressed={pack === n} onClick={() => setPack(n === pack ? 0 : n)}>
          {n} {n === 1 ? "книга" : "книг"}<b>{rub(price)}</b>
        </button>;
      })}</div>
      {pack > 0 && <small role="status">
        {selected.length > 0
          ? <>Выбрано книг — {selected.length}. {voiceOutcome(remaining, selected.length, pack)}.</>
          : <>Пакет +{pack}. {voiceOutcome(remaining, 0, pack)}. Отметьте книги ниже или купите заранее.</>}
      </small>}
      {pack > 0 && <Buy key={pack} label={`Купить · ${pack} ${voices(pack)}`} product={`video_${pack}`} initData={session.initData}
        title={`За одну озвучку · ${rub(currentStore.prices[`video_${pack}`] / pack)}`}
        done={data => { session.updateStore(data); setPack(0); setMessageBook(undefined); setError(""); setMessage("Пакет добавлен."); }} />}
    </div>}
    {!messageBook && (error || message) && <p role="status" className={error ? "error" : "notice"}>{error || message}</p>}
    {!session.booksError && !books.length && <p>Здесь появится ваша первая книга.</p>}
    {books.map(book => <article key={book.id} className="shop-card">
      <button className="book-row" disabled={busy} onClick={() => run(async () => {
        await sendBook(book.id, session.initData); return "PDF отправлен в Telegram.";
      }, book.id)}>
        {book.cover_url && <img src={book.cover_url} alt="" />}
        <span className="theme-text"><strong>{book.title}</strong>
          <em>{book.mini ? "Мини-книга" : "Книга"} · {new Date(book.created_at).toLocaleDateString("ru-RU")} · Получить PDF</em></span>
      </button>
      {messageBook === book.id && <p id={`book-status-${book.id}`} role="status" className={error ? "error" : "notice"}>
        {busy ? "Отправляем PDF…" : error || message}
      </p>}
      {currentStore.video_enabled && (book.video_state === "reserved" ? <small>Готовим видео…</small>
        : book.video_state !== "ready" && canSelect && <label className="check-line"><input type="checkbox" checked={selected.includes(book.id)}
          onChange={event => setPicked(event.target.checked ? [...selected, book.id] : selected.filter(id => id !== book.id))} />Выбрать для озвучки</label>)}
      <div className="print-links">
        <button className="text-link" onClick={() => {
          listTop.current = chrome.stageRef.current?.scrollTop ?? 0;
          setPrinting(book.id);
        }}>Обсудить печать</button>
        <button className="text-link" disabled={busy || printPdfSent.has(book.id)} onClick={() => run(async () => {
          await post(`orders/${book.id}/print-pdf`, session.initData);
          return "PDF отправлен в бота.";
        }, book.id, () => setPrintPdfSent(prev => new Set(prev).add(book.id)))}>
          {printPdfSent.has(book.id) ? "PDF уже отправлен" : "Ваша книга"}
        </button>
      </div>
    </article>)}
    {canSelect && selected.length > 0 && <div className="video-actions">
      <small>Выбрано — {selected.length}. {pack ? `Пакет +${pack}. ` : ""}{voiceOutcome(remaining, selected.length, pack)}</small>
      {selected.length > remaining
        ? !pack && packs.length > 0 && <button className="primary" onClick={() => chrome.stageRef.current?.scrollTo(0, 0)}>Выбрать пакет озвучек</button>
        : <button className="primary" disabled={busy} onClick={() => video(selected)}>Озвучить выбранные</button>}
    </div>}
  </section>;
}

function PrintForm({ book, initData, close }: { book: BookCard; initData: string; close: () => void }) {
  const [copies, setCopies] = useState("1");
  const [city, setCity] = useState("");
  const [binding, setBinding] = useState("Подобрать");
  const [wishes, setWishes] = useState("");
  const [review, setReview] = useState(false);
  const [busy, setBusy] = useState(false);
  const [number, setNumber] = useState("");
  const [error, setError] = useState("");
  async function submit() {
    setBusy(true);
    try {
      const data = await post<{number: string}>(`orders/${book.id}/print`, initData, {copies, city, binding, wishes});
      setNumber(data.number);
      setError("");
    } catch (reason) { setError(explain(reason)); }
    finally { setBusy(false); }
  }
  return <section className="family"><div className="shop-card">
    <strong>Печать · {book.title}</strong>
    {number ? <p>Заявка №{number} у менеджера. Ответ придёт в Telegram.</p> : <>
      <small>Менеджер рассчитает стоимость. Фото и файл книги не отправляем. Оплаты сейчас нет.</small>
      {review ? <>
        <p>Экземпляров — {copies}. Город — {city}. Переплёт — {binding}. {wishes}</p>
        <button className="primary" disabled={busy} onClick={submit}>{busy ? "Отправляем…" : "Отправить менеджеру"}</button>
        <button className="ghost" disabled={busy} onClick={() => setReview(false)}>Изменить</button>
      </> : <>
        <label>Экземпляров<input type="number" min={1} value={copies} onChange={event => setCopies(event.target.value)} /></label>
        <label>Город доставки<input maxLength={120} value={city} onChange={event => setCity(event.target.value)} /></label>
        <label>Переплёт<select value={binding} onChange={event => setBinding(event.target.value)}>
          <option value="Подобрать">Выберите переплёт</option><option>Твёрдый</option><option>Мягкий</option>
        </select></label>
        <label>Срок и пожелания<textarea maxLength={600} value={wishes} onChange={event => setWishes(event.target.value)} /></label>
        <button className="primary" disabled={!city.trim() || !Number.isInteger(+copies) || +copies < 1} onClick={() => setReview(true)}>Проверить заявку</button>
      </>}
    </>}
    {error && <p className="error">{error}</p>}
    <button className="text-link" onClick={close}>К списку книг</button>
  </div></section>;
}
