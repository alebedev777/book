import { useEffect, useRef } from "react";
import { MicButton, useSpeechField } from "./MicButton";

export function ClientText({
  id = "client-text",
  value,
  onChange,
  placeholder = "Сообщение",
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

  useEffect(() => {
    const field = fieldRef.current;
    if (!field) return;
    field.style.height = "0px";
    field.style.height = `${Math.min(field.scrollHeight, 160)}px`;
  }, [value]);

  return (
    <div className="client-text">
      <div className="tg-compose">
        <textarea
          ref={fieldRef}
          id={id}
          className={speech.listening ? "hearing" : ""}
          aria-label={label}
          value={value}
          maxLength={maxLength}
          rows={1}
          placeholder={placeholder}
          onChange={(event) => {
            if (speech.listening) speech.stop();
            onChange(event.target.value);
          }}
        />
        {showMic ? <MicButton listening={speech.listening} onClick={speech.toggle} /> : null}
      </div>
      {withVoice ? (
        <p className={speech.listening ? "voice-hint live" : "voice-hint"} aria-live="polite">
          {speech.listening ? "Слушаю — говорите, текст появится здесь" : speech.hint}
        </p>
      ) : null}
    </div>
  );
}
