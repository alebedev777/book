import type { Step } from "./wizard";
import { tapHaptic } from "./telegram";

export type Panel = "books" | "referrals" | "profile";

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
  const fill = stepNumber ? Math.min(100, (stepNumber / stepCount) * 100) : 0;
  return (
    <header className="top">
      <div className={stepNumber ? "step-meta on" : "step-meta"}>
        <div>
          <p className="step-label">
            Шаг <span className="step-index">{stepNumber ?? 1}</span> из {stepCount}
          </p>
          <div className="meter" aria-hidden="true">
            <span style={{ width: `${fill}%` }} />
          </div>
        </div>
      </div>
      <h1>{title}</h1>
      <p className="lede">{lede}</p>
    </header>
  );
}

export function WizardDock({
  editing,
  loading,
  step,
  showBack,
  canSave,
  canAdvance,
  creditsLeft,
  onCancel,
  onSave,
  onBack,
  onNext,
  panel,
  clientName,
  clientPhoto,
  showStepActions,
  onOpenPanel,
  onOpenFlow,
}: {
  editing: boolean;
  loading: boolean;
  step: Step;
  showBack: boolean;
  canSave: boolean;
  canAdvance: boolean;
  creditsLeft: boolean;
  onCancel: () => void;
  onSave: () => void;
  onBack: () => void;
  onNext: () => void;
  panel: Panel | null;
  clientName: string;
  clientPhoto: string | null;
  showStepActions: boolean;
  onOpenPanel: (panel: Panel) => void;
  onOpenFlow: () => void;
}) {
  const label = editing
    ? loading
      ? "Сохраняем…"
      : "Сохранить"
    : step === "confirm"
      ? loading
        ? "Отправляем…"
        : creditsLeft
          ? "Создать книгу"
          : "Нужна оплата"
      : loading
        ? "Сохраняем…"
        : "Дальше";

  const showPrimary = !panel && (editing || showStepActions);
  const showBackButton = !panel && (editing || showBack);

  return (
    <>
      <footer className={showBackButton || showPrimary ? "dock" : "dock off"}>
          <div className="dock-actions">
            {editing ? (
              <button type="button" className="back" onClick={onCancel} disabled={loading}>
                Отмена
              </button>
            ) : (
              showBack && (
                <button type="button" className="back" onClick={onBack}>
                  Назад
                </button>
              )
            )}
            {showPrimary && (
              <button
                type="button"
                className="primary"
                disabled={editing ? !canSave || loading : !canAdvance || loading}
                onClick={editing ? onSave : onNext}
              >
                {label}
              </button>
            )}
          </div>
      </footer>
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
          className={panel === "profile" ? "on" : ""}
          aria-label="Профиль"
          onClick={() => openMenu("profile", onOpenPanel)}
        >
          {clientPhoto ? <img src={clientPhoto} alt="" /> : <span className="menu-avatar">{clientName.slice(0, 1).toUpperCase()}</span>}
        </button>
      </nav>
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
