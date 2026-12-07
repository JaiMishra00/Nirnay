import { useId } from "react";
import type { Stakeholder } from "../types/session";

export type ChatSubmitLabel = "Send" | "Retry send" | "Refresh session";

interface ChatComposerProps {
  stakeholders: Stakeholder[];
  recipientId: string | null;
  onRecipientChange: (id: string | null) => void;
  draft: string;
  onDraftChange: (text: string) => void;
  onSubmit: () => void;
  submitLabel: ChatSubmitLabel;
  pending: boolean;
  completed: boolean;
  error: string | undefined;
}

export default function ChatComposer({ stakeholders, recipientId, onRecipientChange,
  draft, onDraftChange, onSubmit, submitLabel, pending, completed, error }: ChatComposerProps) {
  const id = useId();
  const status = pending ? "Waiting for the boardroom…" : completed ? "This session is complete." : undefined;

  return (
    <form className="composer" onSubmit={(event) => {
      event.preventDefault();
      onSubmit();
    }}>
      <label htmlFor={`${id}-recipient`}>Recipient</label>
      <select id={`${id}-recipient`} value={recipientId ?? ""} style={{ gridColumn: "1 / -1" }}
        disabled={pending || completed} onChange={(event) => onRecipientChange(event.target.value || null)}>
        <option value="">Boardroom</option>
        {stakeholders.map((person) => (
          <option key={person.id} value={person.id}>{person.displayName} ({person.role})</option>
        ))}
      </select>
      <label htmlFor={`${id}-message`}>Message</label>
      <textarea id={`${id}-message`} rows={2} maxLength={2000} value={draft}
        onChange={(event) => onDraftChange(event.target.value)} readOnly={pending || completed}
        aria-describedby={error ? `${id}-error` : undefined} />
      <button type="submit" className="primary-button"
        disabled={pending || completed || (submitLabel !== "Refresh session" && !draft.trim())}>
        {submitLabel}
      </button>
      {status && <small role="status" className="muted" style={{ gridColumn: "1 / -1" }}>{status}</small>}
      {error && <small id={`${id}-error`} role="alert" style={{ gridColumn: "1 / -1" }}>{error}</small>}
    </form>
  );
}
