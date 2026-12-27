import { useState } from "react";
import type { Referrals } from "../api/api";

function CopiedIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth="1.7" />
      <path d="M8 12.2 10.8 15 16 9.2" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function ReferralsPanel({ data, link }: { data: Referrals; link: string }) {
  const [copied, setCopied] = useState(false);

  async function copyLink() {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link);
    } catch {
      const field = document.createElement("textarea");
      field.value = link;
      field.setAttribute("readonly", "true");
      document.body.appendChild(field);
      field.select();
      document.execCommand("copy");
      field.remove();
    }
    setCopied(true);
  }

  const invited = data.invited;

  return (
    <div className={invited.length === 0 ? "panel invite-panel empty" : "panel invite-panel"}>
      <div className="invite-hero">
        <strong>{data.count}</strong>
        <span>оплатили по ссылке</span>
      </div>
      <div className="invite-scroll">
        {invited.length === 0 && <p className="quiet">Здесь появятся друзья после первой оплаты.</p>}
        <ul className="invite-list">
          {invited.map((person, index) => (
            <li key={`${person.first_name}-${person.username ?? index}`}>
              {person.photo_url ? (
                <img src={person.photo_url} alt="" />
              ) : (
                <span className="invite-avatar">{person.first_name.slice(0, 1).toUpperCase()}</span>
              )}
              <span className="invite-name">
                <strong>{person.first_name}</strong>
                {person.username ? <em>@{person.username}</em> : null}
              </span>
            </li>
          ))}
        </ul>
      </div>
      <button type="button" className="primary copy-link" onClick={() => void copyLink()} disabled={!link}>
        {copied ? <CopiedIcon /> : null}
        {copied ? "Ссылка скопирована" : "Скопировать ссылку"}
      </button>
      {!link && <p className="quiet">Ссылка пока недоступна. Попробуйте позже.</p>}
    </div>
  );
}
