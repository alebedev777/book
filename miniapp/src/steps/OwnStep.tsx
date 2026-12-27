import { useEffect, useRef, ViewTransition } from "react";
import { WideComposeField } from "../ui/WideComposeField";
import { GREETING, type useOwnTalk } from "../wizard/ownTalk";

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
        {talk.lines.some((line) => line.text === GREETING) ? (
          <ViewTransition exit="greeting-out" default="none">
            <p className="own-bubble">{GREETING}</p>
          </ViewTransition>
        ) : null}
        {talk.lines
          .filter((line) => line.text !== GREETING)
          .map((line, index) => (
            <p key={`${line.role}-${index}`} className={line.role === "user" ? "own-bubble mine" : "own-bubble"}>
              {line.text}
            </p>
          ))}
        {talk.busy ? <p className="own-bubble">…</p> : null}
      </div>
      <WideComposeField
        className="client-text"
        id="own-draft"
        value={talk.draft}
        onChange={talk.setDraft}
        placeholder="Ваше сообщение"
        maxLength={2000}
        rows={1}
        growMax={120}
        onSend={() => void talk.send(initData)}
        sending={talk.busy}
      />
      {talk.error ? <p className="error">{talk.error}</p> : null}
    </div>
  );
}
