import type { ReactNode } from "react";
import { WideComposeField } from "./WideComposeField";

export function ClientText({
  id = "client-text",
  value,
  onChange,
  placeholder = "Опишите подробно — текстом или голосом",
  maxLength = 1000,
  autoFocus = false,
  withVoice = true,
  label = "Сообщение",
  onSend,
  sending = false,
}: {
  id?: string;
  value: string;
  onChange: (next: string) => void;
  placeholder?: string;
  maxLength?: number;
  autoFocus?: boolean;
  withVoice?: boolean;
  label?: ReactNode;
  onSend?: () => void;
  sending?: boolean;
}) {
  return (
    <WideComposeField
      className="client-text"
      id={id}
      label={label}
      value={value}
      onChange={onChange}
      placeholder={placeholder}
      maxLength={maxLength}
      autoFocus={autoFocus}
      withVoice={withVoice}
      onSend={onSend}
      sending={sending}
    />
  );
}