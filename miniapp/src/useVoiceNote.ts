import { useEffect, useRef, useState } from "react";

const MAX_SECONDS = 120;

function pickMime(): string | undefined {
  if (typeof MediaRecorder === "undefined") return undefined;
  const candidates = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];
  return candidates.find((type) => MediaRecorder.isTypeSupported(type));
}

function formatSeconds(total: number): string {
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function useVoiceNote() {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [supported, setSupported] = useState(true);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const mimeRef = useRef<string>("audio/webm");
  const tickRef = useRef<number | null>(null);

  useEffect(() => {
    setSupported(Boolean(typeof navigator !== "undefined" && navigator.mediaDevices && pickMime()));
  }, []);

  useEffect(() => {
    return () => {
      if (tickRef.current) window.clearInterval(tickRef.current);
      streamRef.current?.getTracks().forEach((track) => track.stop());
      if (recorderRef.current && recorderRef.current.state !== "inactive") {
        recorderRef.current.stop();
      }
    };
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  function clear() {
    if (recording) void stop();
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setBlob(null);
    setSeconds(0);
    setError(null);
  }

  async function start() {
    if (recording || blob) return;
    setError(null);
    const mime = pickMime();
    if (!mime) {
      setSupported(false);
      setError("Запись голоса недоступна в этом браузере.");
      return;
    }
    mimeRef.current = mime;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const recorder = new MediaRecorder(stream, { mimeType: mime });
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        streamRef.current?.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        const next = new Blob(chunksRef.current, { type: mimeRef.current });
        chunksRef.current = [];
        setBlob(next);
        setPreviewUrl(URL.createObjectURL(next));
        setRecording(false);
        if (tickRef.current) {
          window.clearInterval(tickRef.current);
          tickRef.current = null;
        }
      };
      recorderRef.current = recorder;
      recorder.start(250);
      setRecording(true);
      setSeconds(0);
      tickRef.current = window.setInterval(() => {
        setSeconds((value) => {
          if (value + 1 >= MAX_SECONDS) {
            const active = recorderRef.current;
            if (active && active.state !== "inactive") active.stop();
            return MAX_SECONDS;
          }
          return value + 1;
        });
      }, 1000);
    } catch {
      setError("Нет доступа к микрофону.");
    }
  }

  async function stop() {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state === "inactive") return;
    recorder.stop();
    recorderRef.current = null;
  }

  async function toggle() {
    if (recording) {
      await stop();
      return;
    }
    await start();
  }

  return {
    supported,
    recording,
    seconds,
    blob,
    previewUrl,
    error,
    formatSeconds,
    toggle,
    clear,
  };
}