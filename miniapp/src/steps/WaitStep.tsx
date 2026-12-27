import type { Order } from "../api/api";
import { SupportButton } from "../panels/SupportButton";
import { BookCover } from "../ui/BookCover";
import { PHASES, phaseState } from "../wizard/progress";

export function WaitStep({
  order,
  preview,
  classTitle,
  portraitUrl,
  onAnother,
  onReview,
  loading,
  initData,
}: {
  order: Order;
  preview?: string;
  classTitle: string;
  portraitUrl: string | null;
  onAnother: () => void;
  onReview: () => void;
  loading: boolean;
  initData: string;
}) {
  if (order.status === "failed") {
    return <div className="wait">
      <p className="quiet">Текст и стиль сохранены до закрытия приложения. Перед повтором проверим заказ и баланс.</p>
      <button className="primary" disabled={loading} onClick={onReview}>
        {loading ? "Проверяем заказ…" : "Вернуться к подтверждению"}
      </button>
      <SupportButton initData={initData} disabled={loading} />
      <button className="ghost" disabled={loading} onClick={onAnother}>Очистить и начать заново</button>
    </div>;
  }
  return (
    <div className="wait">
      <BookCover
        image={preview}
        title={classTitle}
        photo={portraitUrl}
        working={order.status !== "done"}
      />
      {order.status !== "done" && (
        <>
          <div className="progress" aria-hidden="true">
            <span style={{ width: `${order.progress_percent}%` }} />
          </div>
          <p className="wait-status">
            {order.status === "pending" ? "В очереди" : `${order.progress_percent}%`}
          </p>
          <ol className="phases">
            {PHASES.map((phase) => (
              <li key={phase.id} data-state={phaseState(order.status, phase.id)}>
                <i />
                {phase.label}
              </li>
            ))}
          </ol>
        </>
      )}
      {order.status === "done" && (
        <div className="preview">
          {order.pdf_url && (
            <a className="primary link" href={order.pdf_url} target="_blank" rel="noreferrer">
              Скачать PDF
            </a>
          )}
          {order.preview_urls?.map((url) => (
            <img key={url} src={url} alt="Превью страницы" />
          ))}
          <button type="button" className="ghost" onClick={onAnother}>
            Создать ещё одну книгу
          </button>
        </div>
      )}
    </div>
  );
}
