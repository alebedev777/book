import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";
import { tapHaptic } from "./telegram";
import { useVoiceNote } from "./useVoiceNote";

export type ClientVoice = {
  blob: Blob | null;
  recording: boolean;
  error: string | null;
};

export type ClientTextHandle = {
  clearVoice: () => void;
};

export const ClientText = forwardRef<
  ClientTextHandle,
  {
    id?: string;
    value: string;
    onChange: (next: string) => void;
    onVoice?: (voice: ClientVoice) => void;
    placeholder?: string;
    maxLength?: number;
    autoFocus?: boolean;
    withVoice?: boolean;
    label?: string;
  }
>(function ClientText(
  {
    id = "client-text",
    value,
    onChange,
    onVoice,
    placeholder = "Напишите сообщение",
    maxLength = 1000,
    autoFocus = false,
    withVoice = true,
    label = "Сообщение",
  },
  ref,
) {
  const fieldRef = useRef<HTMLTextAreaElement>(null);
  const onVoiceRef = useRef(onVoice);
  onVoiceRef.current = onVoice;
  const voice = useVoiceNote();

  useImperativeHandle(ref, () => ({ clearVoice: () => voice.clear() }), [voice]);

  useEffect(() => {
    if (!autoFocus) return;
    fieldRef.current?.focus({ preventScroll: true });
  }, [autoFocus]);

  useEffect(() => {
    onVoiceRef.current?.({
      blob: voice.blob,
      recording: voice.recording,
      error: voice.error,
    });
  }, [voice.blob, voice.recording, voice.error]);

  return (
    <div className="client-text">
      <textarea
        ref={fieldRef}
        id={id}
        className="client-text__field"
        aria-label={label}
        value={value}
        maxLength={maxLength}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
      />
      {withVoice && voice.supported ? (
        <div className="voice-note">
          {voice.blob && voice.previewUrl ? (
            <div className="voice-preview">
              <audio className="voice-player" controls preload="metadata" src={voice.previewUrl} />
              <button type="button" className="ghost voice-clear" onClick={voice.clear}>
                Удалить
              </button>
            </div>
          ) : (
            <button
              type="button"
              className={voice.recording ? "voice-mic recording" : "voice-mic"}
              onClick={() => {
                tapHaptic();
                void voice.toggle();
              }}
            >
              <MicIcon />
              <span>{voice.recording ? `Стоп · ${voice.formatSeconds(voice.seconds)}` : "Записать голосовое"}</span>
            </button>
          )}
        </div>
      ) : null}
    </div>
  );
});

function MicIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 14.5a3 3 0 0 0 3-3V7a3 3 0 1 0-6 0v4.5a3 3 0 0 0 3 3Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
      />
      <path d="M6.5 11.5v.5a5.5 5.5 0 0 0 11 0v-.5" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
      <path d="M12 17.5v3" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    </svg>
  );
}
