import type { Order } from "../api";
import { BookCover } from "../BookCover";
import { PHASES, phaseState } from "../progress";

export function WaitStep({
  order,
  preview,
  classTitle,
  portraitUrl,
  onAnother,
}: {
  order: Order;
  preview?: string;
  classTitle: string;
  portraitUrl: string | null;
  onAnother: () => void;
}) {
  if (order.status === "failed") {
    return <button type="button" className="ghost" onClick={onAnother}>Начать заново</button>;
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
