/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL: string;
  readonly VITE_THANKS_HOLD_MS?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}