import { useEffect, useRef, useState } from "react";

type SpeechErrorEvent = Event & { error?: string };

function recognitionCtor(): SpeechRecognitionConstructor | null {
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

export function useSpeechField(value: string, onChange: (next: string) => void, limit: number) {
  const [listening, setListening] = useState(false);
  const [hint, setHint] = useState<string | null>(null);
  const recRef = useRef<SpeechRecognition | null>(null);
  const prefixRef = useRef("");
  const valueRef = useRef(value);
  valueRef.current = value;

  function stop() {
    const rec = recRef.current;
    recRef.current = null;
    rec?.stop();
    setListening(false);
  }

  useEffect(() => {
    return () => {
      recRef.current?.abort();
      recRef.current = null;
    };
  }, []);

  function toggle() {
    if (recRef.current) {
      stop();
      return;
    }
    const Ctor = recognitionCtor();
    if (!Ctor) {
      setHint("Этот браузер не распознаёт речь. Напишите текстом.");
      return;
    }
    const rec = new Ctor();
    rec.lang = "ru-RU";
    rec.continuous = true;
    rec.interimResults = true;
    const current = valueRef.current.trim();
    prefixRef.current = current ? `${current} ` : "";
    rec.onresult = (event) => {
      let spoken = "";
      for (let i = 0; i < event.results.length; i += 1) {
        spoken += event.results[i][0].transcript;
      }
      onChange((prefixRef.current + spoken).slice(0, limit));
    };
    rec.onerror = (event) => {
      const code = (event as SpeechErrorEvent).error;
      if (code === "not-allowed" || code === "service-not-allowed") {
        setHint("Нужен доступ к микрофону — разрешите его в браузере.");
      } else if (code !== "no-speech" && code !== "aborted") {
        setHint("Не получилось распознать. Попробуйте ещё раз или напишите текстом.");
      }
      recRef.current = null;
      setListening(false);
    };
    rec.onend = () => {
      if (recRef.current === rec) recRef.current = null;
      setListening(false);
    };
    try {
      rec.start();
      recRef.current = rec;
      setListening(true);
      setHint(null);
    } catch {
      setHint("Не получилось включить микрофон.");
    }
  }

  return { listening, hint, toggle, stop };
}

export function MicButton({ listening, onClick }: { listening: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      className={listening ? "mic live" : "mic"}
      onClick={onClick}
      aria-pressed={listening}
      aria-label={listening ? "Остановить запись" : "Записать голосом"}
    >
      <MicIcon />
    </button>
  );
}

function MicIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 15.2a3.2 3.2 0 0 0 3.2-3.2V7.2a3.2 3.2 0 0 0-6.4 0v4.8a3.2 3.2 0 0 0 3.2 3.2Z"
        fill="currentColor"
      />
      <path
        d="M7 11.2a.9.9 0 0 0-1.8 0 6.8 6.8 0 0 0 5.9 6.74V20h-2.2a.9.9 0 0 0 0 1.8h6.2a.9.9 0 0 0 0-1.8H13v-2.06A6.8 6.8 0 0 0 18.8 11.2a.9.9 0 0 0-1.8 0 5 5 0 0 1-10 0Z"
        fill="currentColor"
      />
    </svg>
  );
}
