import { type ReactNode, useEffect, useRef } from "react";
import { MicButton, useSpeechField } from "./MicButton";

export function WideComposeField({
  className = "",
  id,
  label,
  value,
  onChange,
  placeholder,
  maxLength,
  rows = 5,
  growMax,
  autoFocus = false,
  withVoice = true,
  onSend,
  sending = false,
  canSend = value.trim().length >= 2,
  sendLabel = "Отправить",
}: {
  className?: string;
  id: string;
  label?: ReactNode;
  value: string;
  onChange: (next: string) => void;
  placeholder: string;
  maxLength: number;
  rows?: number;
  growMax?: number;
  autoFocus?: boolean;
  withVoice?: boolean;
  onSend?: () => void;
  sending?: boolean;
  canSend?: boolean;
  sendLabel?: string;
}) {
  const fieldRef = useRef<HTMLTextAreaElement>(null);
  const speech = useSpeechField(value, onChange, maxLength);
  const hasText = value.trim().length > 0;
  const showMic = withVoice && (!hasText || !onSend || (speech.listening && !canSend));

  useEffect(() => {
    if (!autoFocus) return;
    fieldRef.current?.focus({ preventScroll: true });
  }, [autoFocus]);

  useEffect(() => {
    const field = fieldRef.current;
    if (!field || !growMax) return;
    field.style.height = "0px";
    field.style.height = `${Math.min(field.scrollHeight, growMax)}px`;
  }, [value, growMax]);

  return (
    <div className={`wide-compose ${className}`.trim()}>
      {label ? (
        <div className="story-head">
          <label className="field-label" htmlFor={id}>
            {label}
          </label>
        </div>
      ) : null}
      <div className="wide-field-box">
        <textarea
          ref={fieldRef}
          id={id}
          className={`wide-field ${speech.listening ? "hearing" : ""}`}
          value={value}
          maxLength={maxLength}
          rows={rows}
          placeholder={placeholder}
          aria-label={label ? undefined : placeholder}
          onChange={(event) => {
            if (speech.listening) speech.stop();
            onChange(event.target.value);
          }}
          onKeyDown={(event) => {
            if (!onSend || event.key !== "Enter" || event.shiftKey) return;
            event.preventDefault();
            if (sending || !canSend) return;
            if (speech.listening) speech.stop();
            onSend();
          }}
        />
        {showMic ? (
          <MicButton listening={speech.listening} onClick={speech.toggle} />
        ) : onSend ? (
          <button
            type="button"
            className="own-send"
            disabled={sending || !canSend}
            aria-label={sending ? "Отправляем…" : sendLabel}
            onClick={() => {
              if (speech.listening) speech.stop();
              onSend();
            }}
          >
            <SendIcon />
          </button>
        ) : null}
      </div>
      {withVoice ? (
        <p className={speech.listening ? "voice-hint live" : "voice-hint"} aria-live="polite">
          {speech.listening ? "Слушаю — говорите, текст появится здесь" : speech.hint}
        </p>
      ) : null}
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