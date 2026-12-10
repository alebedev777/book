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
  autoFocus = false,
  withVoice = true,
}: {
  className?: string;
  id: string;
  label: ReactNode;
  value: string;
  onChange: (next: string) => void;
  placeholder: string;
  maxLength: number;
  rows?: number;
  autoFocus?: boolean;
  withVoice?: boolean;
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
    <div className={`wide-compose ${className}`.trim()}>
      <div className="story-head">
        <label className="field-label" htmlFor={id}>
          {label}
        </label>
      </div>
      <div className="wide-field-box">
        <textarea
          ref={fieldRef}
          id={id}
          className={`wide-field ${speech.listening ? "hearing" : ""}`}
          value={value}
          maxLength={maxLength}
          rows={rows}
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