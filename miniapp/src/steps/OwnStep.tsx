import { useEffect, useRef, ViewTransition } from "react";
import { MicButton, useSpeechField } from "../MicButton";
import { GREETING, type useOwnTalk } from "../ownTalk";

type Talk = ReturnType<typeof useOwnTalk>;

export function OwnStep({ talk, initData }: { talk: Talk; initData: string }) {
  const logRef = useRef<HTMLDivElement>(null);
  const fieldRef = useRef<HTMLTextAreaElement>(null);
  const speech = useSpeechField(talk.draft, talk.setDraft, 2000);

  useEffect(() => {
    const field = fieldRef.current;
    if (!field) return;
    field.style.height = "0px";
    field.style.height = `${Math.min(field.scrollHeight, 120)}px`;
  }, [talk.draft]);

  useEffect(() => {
    const log = logRef.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [talk.lines, talk.busy]);

  const hasText = talk.draft.trim().length > 0;
  const showMic = speech.listening || !hasText;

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
      <form
        className="tg-compose"
        onSubmit={(event) => {
          event.preventDefault();
          if (speech.listening) speech.stop();
          void talk.send(initData);
        }}
      >
        <textarea
          ref={fieldRef}
          className={speech.listening ? "hearing" : ""}
          value={talk.draft}
          maxLength={2000}
          rows={1}
          placeholder="Ваше сообщение"
          aria-label="Сообщение"
          onChange={(event) => {
            if (speech.listening) speech.stop();
            talk.setDraft(event.target.value);
          }}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              if (speech.listening) speech.stop();
              void talk.send(initData);
            }
          }}
        />
        {showMic ? (
          <MicButton listening={speech.listening} onClick={speech.toggle} />
        ) : (
          <button type="submit" className="own-send" disabled={talk.busy} aria-label="Отправить">
            <SendIcon />
          </button>
        )}
      </form>
      {speech.listening || speech.hint ? (
        <p className={speech.listening ? "voice-hint live" : "voice-hint"} aria-live="polite">
          {speech.listening ? "Слушаю — говорите, текст появится здесь" : speech.hint}
        </p>
      ) : null}
      {talk.error ? <p className="error">{talk.error}</p> : null}
    </div>
  );
}

function SendIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M4.5 11.2 19 4.8l-6.2 14.2-2.1-5.6-6.2-2.2Z" fill="currentColor" />
    </svg>
  );
}
