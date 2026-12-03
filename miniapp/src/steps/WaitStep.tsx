import type { Order } from "../api";
import { BookCover } from "../BookCover";
import { PHASES, phaseState, statusLabel } from "../progress";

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
  return (
    <div className="wait">
      <BookCover
        image={preview}
        title={classTitle}
        photo={portraitUrl}
        working={order.status !== "done" && order.status !== "failed"}
      />
      <div className="progress" aria-hidden="true">
        <span style={{ width: `${order.progress_percent}%` }} />
      </div>
      <p className="wait-status">
        {order.progress_percent}% · {statusLabel(order.status)}
      </p>
      <ol className="phases">
        {PHASES.map((phase) => (
          <li key={phase.id} data-state={phaseState(order.status, phase.id)}>
            <i />
            {phase.label}
          </li>
        ))}
      </ol>
      {order.status === "done" && (
        <div className="preview">
          {order.preview_urls?.map((url) => (
            <img key={url} src={url} alt="Превью страницы" />
          ))}
          {order.pdf_url && (
            <a className="primary link" href={order.pdf_url} target="_blank" rel="noreferrer">
              Скачать PDF
            </a>
          )}
          <button type="button" className="ghost" onClick={onAnother}>
            Новая сказка
          </button>
        </div>
      )}
      {order.status === "failed" && <p className="error">{order.error_message}</p>}
    </div>
  );
}
