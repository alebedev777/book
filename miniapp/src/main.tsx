import { mockTelegramEnv } from "@telegram-apps/sdk-react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { ErrorBoundary } from "./ui/ErrorBoundary";
import "./styles.css";

if (import.meta.env.DEV && !window.Telegram?.WebApp?.initData) {
  mockTelegramEnv({
  themeParams: {
    bgColor: "#17212b",
    textColor: "#f5f5f5",
    hintColor: "#708499",
    linkColor: "#6ab3f3",
    buttonColor: "#5288c1",
    buttonTextColor: "#ffffff",
    secondaryBgColor: "#232e3c",
  },
  initData: {
    user: {
      id: 900001,
      firstName: "Dev",
      lastName: "User",
      username: "devuser",
      languageCode: navigator.language,
    },
    authDate: new Date(),
    hash: "dev-local-preview",
    signature: "dev-local-preview",
  },
  version: "8.0",
  platform: "tdesktop",
});
}

const root = document.getElementById("root");
if (!root) throw new Error("Не найден корневой элемент приложения.");

createRoot(root).render(
  <StrictMode>
    <ErrorBoundary fallback={
      <div className="app profile-retry">
        <p role="alert">Что-то пошло не так. Обновите приложение.</p>
        <button className="primary" type="button" onClick={() => location.reload()}>Обновить</button>
      </div>
    }>
      <App />
    </ErrorBoundary>
  </StrictMode>
);