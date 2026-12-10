import { useEffect, useRef } from "react";
import { MicButton, useSpeechField } from "./MicButton";

export function ClientText({
  id = "client-text",
  value,
  onChange,
  placeholder = "Опишите подробно — текстом или голосом",
  maxLength = 1000,
  autoFocus = false,
  withVoice = true,
  label = "Сообщение",
}: {
  id?: string;
  value: string;
  onChange: (next: string) => void;
  placeholder?: string;
  maxLength?: number;
  autoFocus?: boolean;
  withVoice?: boolean;
  label?: string;
}) {
  const fieldRef = useRef<HTMLTextAreaElement>(null);
  const speech = useSpeechField(value, onChange, maxLength);
  const hasText = value.trim().length > 0;
  const showMic = withVoice && (speech.listening || !hasText);

  useEffect(() => {
    if (!autoFocus) return;
    fieldRef.current?.focus({ preventScroll: true });
  }, [autoFocus]);

  return (
    <div className="client-text wide-compose">
      <div className="story-head">
        <label className="field-label" htmlFor={id}>
          {label}
        </label>
        {showMic ? <MicButton listening={speech.listening} onClick={speech.toggle} /> : null}
      </div>
      <textarea
        ref={fieldRef}
        id={id}
        className={`wide-field ${speech.listening ? "hearing" : ""}`}
        value={value}
        maxLength={maxLength}
        rows={5}
        placeholder={placeholder}
        onChange={(event) => {
          if (speech.listening) speech.stop();
          onChange(event.target.value);
        }}
      />
      {withVoice ? (
        <p className={speech.listening ? "voice-hint live" : "voice-hint"} aria-live="polite">
          {speech.listening ? "Слушаю — говорите, текст появится здесь" : speech.hint}
        </p>
      ) : null}
    </div>
  );
}