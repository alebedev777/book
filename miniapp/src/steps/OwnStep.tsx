import { useEffect, useRef } from "react";
import type { useOwnTalk } from "../ownTalk";

type Talk = ReturnType<typeof useOwnTalk>;

export function OwnStep({ talk, initData }: { talk: Talk; initData: string }) {
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const log = logRef.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [talk.lines, talk.busy]);

  return (
    <div className="own-theme">
      <div className="own-log" ref={logRef}>
        {talk.lines.map((line, index) => (
          <p key={`${line.role}-${index}`} className={line.role === "user" ? "own-bubble mine" : "own-bubble"}>
            {line.text}
          </p>
        ))}
        {talk.busy ? <p className="own-bubble">…</p> : null}
      </div>
      <form
        className="own-compose"
        onSubmit={(event) => {
          event.preventDefault();
          void talk.send(initData);
        }}
      >
        <textarea
          value={talk.draft}
          maxLength={2000}
          rows={2}
          placeholder="Напишите сообщение"
          aria-label="Сообщение"
          onChange={(event) => talk.setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void talk.send(initData);
            }
          }}
        />
        <button type="submit" className="primary" disabled={talk.draft.trim().length < 2 || talk.busy}>
          Отправить
        </button>
      </form>
      {talk.error ? <p className="error">{talk.error}</p> : null}
    </div>
  );
}
