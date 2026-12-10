import { MicButton, useSpeechField } from "./MicButton";

const LIMIT = 2000;

export function StoryVoice({
  value,
  onChange,
  placeholder,
}: {
  value: string;
  onChange: (next: string) => void;
  placeholder: string;
}) {
  const speech = useSpeechField(value, onChange, LIMIT);
  const hasText = value.trim().length > 0;
  const showMic = speech.listening || !hasText;

  return (
    <div className="story-voice wide-compose">
      <div className="story-head">
        <label className="field-label" htmlFor="story-problem">
          История <span>можно пропустить</span>
        </label>
        {showMic ? <MicButton listening={speech.listening} onClick={speech.toggle} /> : null}
      </div>
      <textarea
        id="story-problem"
        className={`wide-field ${speech.listening ? "hearing" : ""}`}
        value={value}
        placeholder={placeholder}
        onChange={(event) => {
          if (speech.listening) speech.stop();
          onChange(event.target.value);
        }}
        rows={5}
        maxLength={LIMIT}
      />
      <p className={`voice-hint ${speech.listening ? "live" : ""}`} aria-live="polite">
        {speech.listening ? "Слушаю — говорите, текст появится здесь" : speech.hint}
      </p>
    </div>
  );
}
