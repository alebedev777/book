import { voiceOutcome, voices } from "./counts";
import { useLayoutEffect, useRef, useState } from "react";
import { Buy } from "./Buy";
import { sendBook, type BookCard } from "./api";
import type { LibraryWizard } from "./useBookWizard";
import { post, rub } from "./shop";
import { explain } from "./wizard";

const params = new URLSearchParams(globalThis.location?.search);

export function Library({ wizard: w }: { wizard: LibraryWizard }) {
  const store = w.me!.store!;
  const books = [...(w.books ?? [])];
  const focused = params.get("video");
  if (focused) books.sort((a, b) => Number(b.id === focused) - Number(a.id === focused));
  const { pickedBooks: picked, setPickedBooks: setPicked, printBook, setPrinting, setVoicePack: setPack } = w;
  const listTop = useRef(0);
  useLayoutEffect(() => {
    if (!w.stageRef.current) return;
    if (printBook) {
      requestAnimationFrame(() => { w.stageRef.current!.scrollTop = 0; });
    } else {
      w.stageRef.current.scrollTop = listTop.current;
    }
  }, [printBook?.id, w.stageRef]);
  const [messageBook, setMessageBook] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const remaining = store.video_balance;
  const packs = [1, 5, 10].filter(n => store.prices[`video_${n}`]);
  const canSelect = store.video_enabled && (remaining > 0 || packs.length > 0);
  const selected = books.filter(b => picked.includes(b.id) && !b.video_state).map(b => b.id);
  const pack = packs.includes(w.voicePack) ? w.voicePack : 0;
  async function run(task: () => Promise<string>, bookId?: string) {
    if (busy) return;
    setMessageBook(bookId);
    setError("");
    setMessage("");
    setBusy(true);
    let failed = false;
    try { setMessage(await task()); }
    catch (e) { failed = true; setError(explain(e)); }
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
      const result = await post<{ balance: number }>("videos", w.initData, { books: ids });
      w.updateStore({ ...store, video_balance: result.balance });
      setPicked([]);
      w.stageRef.current?.scrollTo(0, 0);
      void w.refreshBooks();
      return "Готовим видео. Пришлём в чат Telegram.";
    });
  }
  if (printBook) return <PrintForm book={printBook} initData={w.initData} close={() => setPrinting(null)} />;
  return <section className="family">
    {canSelect && books.length > 0 && <div className="shop-card">
      <strong>Видео с озвучкой · осталось {remaining}</strong>
      <small>Покупается отдельно. Отметьте любимые книги, когда захотите их озвучить.</small>
      <div className="packs">{packs.map(n => {
        const price = store.prices[`video_${n}`];
        return price && <button key={n} aria-pressed={pack === n} onClick={() => setPack(n === pack ? 0 : n)}>
          {n} {n === 1 ? "книга" : "книг"}<b>{rub(price)}</b>
        </button>;
      })}</div>
      {pack > 0 && <small role="status">
        {selected.length > 0
          ? <>Выбрано книг — {selected.length}. {voiceOutcome(remaining, selected.length, pack)}.</>
          : <>Пакет +{pack}. {voiceOutcome(remaining, 0, pack)}. Отметьте книги ниже или купите заранее.</>}
      </small>}
      {pack > 0 && <Buy key={pack} label={`Купить · ${pack} ${voices(pack)}`} product={`video_${pack}`} initData={w.initData}
        title={`За одну озвучку · ${rub(store.prices[`video_${pack}`] / pack)}`}
        done={data => { w.updateStore(data); setPack(0); setMessageBook(undefined); setError(""); setMessage("Пакет добавлен."); }} />}
    </div>}
    {!messageBook && (error || message) && <p role="status" className={error ? "error" : "notice"}>{error || message}</p>}
    {!w.booksError && !books.length && <p>Здесь появится ваша первая книга.</p>}
    {books.map(book => <article key={book.id} className="shop-card">
      <button className="book-row" disabled={busy} onClick={() => run(async () => {
        await sendBook(book.id, w.initData); return "PDF отправлен в Telegram.";
      }, book.id)}>
        {book.cover_url && <img src={book.cover_url} alt="" />}
        <span className="theme-text"><strong>{book.title}</strong>
          <em>{book.mini ? "Мини-книга" : "Книга"} · {new Date(book.created_at).toLocaleDateString("ru-RU")} · Получить PDF</em></span>
      </button>
      {messageBook === book.id && <p id={`book-status-${book.id}`} role="status" className={error ? "error" : "notice"}>
        {busy ? "Отправляем PDF…" : error || message}
      </p>}
      {store.video_enabled && (book.video_state === "ready" ?
        <button className="text-link" disabled={busy} onClick={() => video([book.id])}>Прислать видео ещё раз · бесплатно</button>
        : book.video_state === "reserved" ? <small>Готовим видео…</small>
        : canSelect && <label className="check-line"><input type="checkbox" checked={selected.includes(book.id)}
          onChange={e => setPicked(e.target.checked ? [...selected, book.id] : selected.filter(id => id !== book.id))} />Выбрать для озвучки</label>)}
      <div className="print-links">
        <button className="text-link" onClick={() => {
          listTop.current = w.stageRef.current?.scrollTop ?? 0;
          setPrinting(book.id);
        }}>Обсудить печать</button>
        <button className="text-link" disabled={busy} onClick={() => run(async () => {
          await post(`orders/${book.id}/print-pdf`, w.initData);
          return "PDF для печати отправлен в Telegram.";
        }, book.id)}>PDF для печати</button>
      </div>
    </article>)}
    {canSelect && selected.length > 0 && <div className="video-actions">
      <small>Выбрано — {selected.length}. {pack ? `Пакет +${pack}. ` : ""}{voiceOutcome(remaining, selected.length, pack)}</small>
      {selected.length > remaining
        ? !pack && packs.length > 0 && <button className="primary" onClick={() => w.stageRef.current?.scrollTo(0, 0)}>Выбрать пакет озвучек</button>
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
    } catch (e) { setError(explain(e)); }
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
        <label>Экземпляров<input type="number" min={1} value={copies} onChange={e => setCopies(e.target.value)} /></label>
        <label>Город доставки<input maxLength={120} value={city} onChange={e => setCity(e.target.value)} /></label>
        <label>Переплёт<select value={binding} onChange={e => setBinding(e.target.value)}>
          <option value="Подобрать">Помогите выбрать</option><option>Твёрдый</option><option>Мягкий</option>
        </select></label>
        <label>Срок и пожелания<textarea maxLength={600} value={wishes} onChange={e => setWishes(e.target.value)} /></label>
        <button className="primary" disabled={!city.trim() || !Number.isInteger(+copies) || +copies < 1} onClick={() => setReview(true)}>Проверить заявку</button>
      </>}
    </>}
    {error && <p className="error">{error}</p>}
    <button className="text-link" onClick={close}>К списку книг</button>
  </div></section>;
}
