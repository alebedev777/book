import type { Order } from "./api";
import type { Step } from "./wizard";

export function WizardHeader({
  clientName,
  clientPhoto,
  booksBalance,
  copy,
  flow,
  step,
  order,
}: {
  clientName: string;
  clientPhoto: string | null;
  booksBalance: number | null;
  copy: { title: string; lede: string; kicker: string } | null;
  flow: Step[];
  step: Step;
  order: Order | null;
}) {
  return (
    <header className="top">
      <div className="client-row">
        <div className="client">
          {clientPhoto ? (
            <img src={clientPhoto} alt="" />
          ) : (
            <span className="avatar">{clientName.slice(0, 1).toUpperCase()}</span>
          )}
          <strong>{clientName}</strong>
        </div>
        <div className="brand-col">
          <p className="brand">Книжка</p>
          <p className="balance">{booksBalance === null ? "" : `${booksBalance} кн.`}</p>
        </div>
      </div>
      {copy && (
        <>
          <p className="step-label">{copy.kicker}</p>
          <h1>{copy.title}</h1>
          <p className="lede">{copy.lede}</p>
          <div className="meter" aria-hidden="true">
            {flow.map((id) => (
              <span
                key={id}
                className={flow.indexOf(id) < flow.indexOf(step) ? "done" : id === step ? "now" : ""}
              />
            ))}
          </div>
        </>
      )}
      {step === "wait" && (
        <>
          <p className="step-label">Создание</p>
          <h1>{order?.status === "done" ? "Книга готова" : "Книга собирается"}</h1>
          <p className="lede">
            {order?.status === "done"
              ? "Страницы можно посмотреть здесь, PDF также придёт в чат с ботом."
              : "Можно закрыть приложение — готовый PDF придёт в чат с ботом."}
          </p>
        </>
      )}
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

  return (
    <footer className="dock">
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
      <button
        type="button"
        className="primary"
        disabled={editing ? !canSave || loading : !canAdvance || loading}
        onClick={editing ? onSave : onNext}
      >
        {label}
      </button>
    </footer>
  );
}
