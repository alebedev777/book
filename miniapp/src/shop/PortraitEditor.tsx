import { useEffect, useRef, useState } from "react";
import type { Character } from "../api/api";
import { post } from "./shop";
import { explain } from "../wizard/wizard";

type Choices = {
  images: string[]; selected: number | null; version: string;
  remaining: number; pending: boolean; failed: boolean;
};

export function PortraitEditor({ child, style, initData, saved }: {
  child: Character; style: string; initData: string; saved: () => void;
}) {
  const people = [{ id: "hero", name: child.name, photo_url: child.photo_url },
    ...(child.context?.people.filter(p => p.in_stories && p.photo_url) ?? [])];
  const [target, setTarget] = useState("hero");
  const person = people.find(p => p.id === target) ?? people[0];
  return <section className="studio">
    <strong>Как они будут выглядеть?</strong>
    <div className="faces">{people.map(p =>
      <button key={p.id} aria-pressed={p.id === person.id} onClick={() => setTarget(p.id)}>
        <img src={p.photo_url!} alt="" />{p.name}
      </button>)}</div>
    <Variants key={`${child.id}/${person.id}/${style}/${person.photo_url}`}
      path={`characters/${child.id}/portraits`} photo={person.photo_url!} target={person.id}
      style={style} initData={initData} saved={saved} />
    {people.length === 1 && <small>Чтобы настроить близкого, добавьте его фото в разделе «Близкие» и разрешите участие.</small>}
  </section>;
}

function Variants({ path, photo, target, style, initData, saved }: {
  path: string; photo: string; target: string; style: string; initData: string; saved: () => void;
}) {
  const [row, setRow] = useState<Choices>();
  const [index, setIndex] = useState(0);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const editing = useRef(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let cancelled = false;
    let timer: number;
    async function read() {
      try {
        const data = await post<Choices>(path, initData, { target, style, action: "read" });
        if (cancelled) return;
        setError("");
        setRow(data);
        if (!data.pending) {
          setIndex(editing.current && !data.failed ? data.images.length - 1 : data.selected ?? 0);
          editing.current = false;
        }
        if (data.pending) timer = window.setTimeout(read, 3200);
      } catch (e) { if (!cancelled) setError(explain(e)); }
    }
    void read();
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [reload, initData, target, style, path]);

  async function change(action: string) {
    if (!row || busy) return;
    setError("");
    setBusy(true);
    try {
      const data = await post<Choices>(path, initData, {
        target, style, index: String(index), action, note, version: row.version,
      });
      setRow(data);
      if (data.pending) { editing.current = action === "edit"; setReload(n => n + 1); setNote(""); }
      if (action === "choose") saved();
    } catch (e) { setError(explain(e)); }
    finally { setBusy(false); }
  }
  const picked = row?.images[index];
  return <>
    {!row && !error && <small>Загружаем образы…</small>}
    {error && <p className="error">{error} <button className="text-link" onClick={() => setReload(n => n + 1)}>Обновить</button></p>}
    {row?.failed && <small>Не удалось нарисовать. Попытка сохранена.</small>}
    {row?.pending && <p role="status">Рисуем… Можно выйти и вернуться позже.</p>}
    {row && !row.pending && !row.images.length && <>
      <small>По фото подготовим три варианта. Можно оставить автоматический образ и сразу продолжить.</small>
      <button className="ghost" disabled={busy} onClick={() => change("generate")}>Нарисовать три варианта</button>
    </>}
    {row && picked && <fieldset disabled={busy || row.pending}>
      <div className="compare"><figure><img src={photo} alt="" /><figcaption>Фото</figcaption></figure>
        <figure><img src={picked} alt="" /><figcaption>{row.selected === index ? "Выбран для книг" : `Вариант ${index + 1}`}</figcaption></figure></div>
      <div className="choices">{row.images.map((image, i) =>
        <button key={image} aria-label={`Вариант ${i + 1}`} aria-pressed={index === i} onClick={() => setIndex(i)}>
          <img src={image} alt="" />{row.selected === i && <span>✓</span>}
        </button>)}</div>
      <button className="primary" disabled={row.selected === index} onClick={() => change("choose")}>
        {row.selected === index ? "Образ сохранён" : "Выбрать для следующих книг"}
      </button>
      {row.remaining > 0 && <><label>Что поправить в варианте {index + 1}?
        <textarea value={note} maxLength={300} onChange={e => setNote(e.target.value)}
          placeholder="Чёлку чуть короче, веснушки оставить" /></label>
        <button className="ghost" disabled={!note.trim()} onClick={() => change("edit")}>Исправить · осталось {row.remaining}</button></>}
      <small>Можно вернуться к любому варианту. Выбор сохраняется для этого стиля.</small>
    </fieldset>}
  </>;
}
