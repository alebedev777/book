import { useEffect, useRef, useState, type CSSProperties } from "react";
import type { Step } from "./wizard";
import { tapHaptic } from "./telegram";

export type Panel = "books" | "referrals" | "profile" | "subscription" | "suggest";

export function WizardHeader({
  title,
  lede,
  stepNumber,
  stepCount,
}: {
  title: string;
  lede: string;
  stepNumber: number | null;
  stepCount: number;
}) {
  const current = stepNumber ?? 0;
  return (
    <header className="top">
      <div className={stepNumber ? "step-meta on" : "step-meta"} aria-hidden={stepNumber === null}>
        <div>
          <p className="step-label">
            Шаг <span className="step-index">{stepNumber}</span>{stepNumber && stepCount > 1 ? ` из ${stepCount}` : ""}
          </p>
          <div
            className="meter"
            role="progressbar"
            aria-valuemin={1}
            aria-valuemax={Math.max(stepCount, 1)}
            aria-valuenow={current || undefined}
            aria-label={stepNumber ? `Шаг ${stepNumber} из ${stepCount}` : undefined}
            style={{ "--steps": Math.max(stepCount, 1), "--at": Math.max(current - 1, 0) } as CSSProperties}
          >
            {Array.from({ length: Math.max(stepCount, 1) }, (_, index) => {
              const n = index + 1;
              const state = !stepNumber ? "todo" : n < stepNumber ? "done" : n === stepNumber ? "current" : "todo";
              return <span key={n} className={`meter-seg ${state}`} />;
            })}
            <i className="meter-now" />
          </div>
        </div>
      </div>
      <h1 key={title}>{title}</h1>
      {lede && <p className="lede" key={lede}>{lede}</p>}
    </header>
  );
}

export function WizardDock({
  addingHero,
  editing: editingHero,
  editingProfile,
  loading,
  step,
  showBack,
  canSave,
  canAdvance,
  creditsLeft,
  freeBook,
  onCancel,
  onSave,
  onBack,
  onNext,
  panel,
  clientName,
  clientPhoto,
  editingPerson,
  onOpenPanel,
  onOpenFlow,
  showMenu,
}: {
  addingHero: boolean;
  editing: boolean;
  editingProfile: boolean;
  loading: boolean;
  step: Step;
  showBack: boolean;
  canSave: boolean;
  canAdvance: boolean;
  creditsLeft: boolean;
  freeBook: boolean;
  onCancel: () => void;
  onSave: () => void;
  onBack: () => void;
  onNext: () => void;
  panel: Panel | null;
  clientName: string;
  clientPhoto: string | null;
  editingPerson: boolean;
  onOpenPanel: (panel: Panel) => void;
  onOpenFlow: () => void;
  showMenu: boolean;
}) {
  const editing = !panel && (editingHero || editingProfile);
  const confirmLabel = freeBook
    ? (creditsLeft ? "Создать бесплатно" : "Пока недоступно")
    : (creditsLeft ? "Создать книгу" : "Нужна оплата");
  const label = editing
    ? loading
      ? "Сохраняем…"
      : "Сохранить"
    : step === "confirm"
      ? loading
        ? "Отправляем…"
        : confirmLabel
      : loading
        ? "Сохраняем…"
        : "Дальше";

  const showPrimary = addingHero || (!panel && step !== "shop" && step !== "wait" && !editingPerson);
  const showBackButton = panel === "subscription" || (!panel && (editing || showBack));
  const wantDock = showBackButton || showPrimary;
  const face = useRef({ back: showBackButton, primary: showPrimary, editing, label });
  if (wantDock) face.current = { back: showBackButton, primary: showPrimary, editing, label };
  const view = face.current;
  const [dockHeld, setDockHeld] = useState(wantDock);
  if (wantDock && !dockHeld) setDockHeld(true);
  if (panel && !wantDock && dockHeld) setDockHeld(false);

  useEffect(() => {
    if (wantDock || panel) return;
    const timer = window.setTimeout(() => setDockHeld(false), 200);
    return () => window.clearTimeout(timer);
  }, [wantDock, panel]);

  return (
    <>
      <footer className={wantDock ? "dock" : "dock off"}>
        {dockHeld && (
          <div className="dock-actions">
            {view.back && !view.primary && !view.editing ?
              <button type="button" className="primary" disabled={loading} onClick={onBack}>Назад</button> :
            <div className={view.editing || view.back ? "back-slot on" : "back-slot"}>
              <button
                type="button"
                className="back"
                tabIndex={view.editing || view.back ? 0 : -1}
                disabled={loading}
                onClick={view.editing && editingHero ? onCancel : onBack}
              >
                {view.editing ? "Отмена" : "Назад"}
              </button>
            </div>}
            {view.primary && (
              <button
                type="button"
                className="primary"
                disabled={loading || (editing && editingHero ? !canSave : !canAdvance)}
                onClick={editing && editingHero ? onSave : onNext}
              >
                {view.label}
              </button>
            )}
          </div>
        )}
      </footer>
      {showMenu && (
      <nav className="menu-bar" aria-label="Меню">
        <button
          type="button"
          className={panel === null ? "on" : ""}
          aria-label="К книге"
          onClick={() => {
            if (panel !== null) tapHaptic();
            onOpenFlow();
          }}
        >
          <FlowIcon />
        </button>
        <button type="button" className={panel === "books" ? "on" : ""} aria-label="Книги" onClick={() => openMenu("books", onOpenPanel)}>
          <BooksIcon />
        </button>
        <button
          type="button"
          className={panel === "referrals" ? "on" : ""}
          aria-label="Приглашения"
          onClick={() => openMenu("referrals", onOpenPanel)}
        >
          <InviteIcon />
        </button>
        <button
          type="button"
          className={panel === "profile" || panel === "subscription" || panel === "suggest" ? "on" : ""}
          aria-label="Профиль"
          onClick={() => openMenu("profile", onOpenPanel)}
        >
          {clientPhoto ? <img src={clientPhoto} alt="" /> : <span className="menu-avatar">{clientName.slice(0, 1).toUpperCase()}</span>}
        </button>
      </nav>
      )}
    </>
  );
}

function FlowIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M5 19.2 6.4 14.8 16.2 5a1.7 1.7 0 0 1 2.4 0l.4.4a1.7 1.7 0 0 1 0 2.4L9.2 17.6 5 19.2Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
      <path d="M14.2 7.2 16.8 9.8" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    </svg>
  );
}

function openMenu(panel: Panel, onOpenPanel: (panel: Panel) => void) {
  tapHaptic();
  onOpenPanel(panel);
}

function BooksIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M5 4.5h9.5A2.5 2.5 0 0 1 17 7v12.5H7.2A2.2 2.2 0 0 0 5 21.7V4.5Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
      />
      <path d="M8 8.5h6M8 12h6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    </svg>
  );
}

function InviteIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="9" cy="9" r="3" fill="none" stroke="currentColor" strokeWidth="1.7" />
      <path
        d="M4.5 18.5c.6-2.4 2.4-3.7 4.5-3.7s3.9 1.3 4.5 3.7"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
      />
      <path d="M17 8v6M14 11h6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    </svg>
  );
}
