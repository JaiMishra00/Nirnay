import { useId, useRef, useState } from "react";
import type { Stakeholder } from "../types/session";

export const MYSELF = "\0myself";
export type ChatSubmitLabel = "Send" | "Retry send" | "Refresh session" | "Save note";

interface ChatComposerProps {
  stakeholders: Stakeholder[];
  recipientId: string | null;
  onRecipientChange: (id: string | null) => void;
  draft: string;
  onDraftChange: (text: string) => void;
  onSubmit: () => void;
  onDiscuss?: () => void;
  submitLabel: ChatSubmitLabel;
  pending: boolean;
  completed: boolean;
  error: string | undefined;
}

export default function ChatComposer({ stakeholders, recipientId, onRecipientChange,
  draft, onDraftChange, onSubmit, onDiscuss, submitLabel, pending, completed, error }: ChatComposerProps) {
  const id = useId();
  const message = useRef<HTMLTextAreaElement>(null);
  const [caret, setCaret] = useState(0);
  const [highlight, setHighlight] = useState(0);
  const [dismissed, setDismissed] = useState(false);
  const mention = /(?:^|\s)@([\p{L}\p{N}_. -]*)$/u.exec(draft.slice(0, caret));
  const query = mention?.[1].trim().toLowerCase();
  const options = [
    { id: null, label: "Boardroom", role: "" },
    ...stakeholders.map((person) => ({ id: person.id, label: person.displayName, role: person.role })),
    { id: MYSELF, label: "Myself", role: "Save to My notes" },
  ];
  const matches = query === undefined || dismissed || pending || completed ? [] :
    options.filter((option) => `${option.label} ${option.role}`.toLowerCase().includes(query));
  const selected = Math.min(highlight, matches.length - 1);
  const recipient = options.find((option) => option.id === recipientId);
  const status = pending ? "Waiting for the boardroom…" : completed ? "This session is complete." : undefined;

  function choose(option: (typeof options)[number]) {
    const start = mention ? caret - mention[1].length - 1 : caret;
    onRecipientChange(option.id);
    onDraftChange(draft.slice(0, start) + draft.slice(caret));
    setCaret(start);
    setDismissed(true);
    requestAnimationFrame(() => { message.current?.focus(); message.current?.setSelectionRange(start, start); });
  }

  return (
    <form className="composer" onSubmit={(event) => {
      event.preventDefault();
      onSubmit();
    }}>
      <label htmlFor={`${id}-message`}>Message</label>
      <div className="mention-composer">
        <div className="composer-address">
          <button type="button" aria-label="Mention a stakeholder or myself" disabled={pending || completed} onClick={() => {
            const cursor = message.current?.selectionStart ?? draft.length;
            const token = cursor > 0 && !/\s/.test(draft[cursor - 1]) ? " @" : "@";
            if (draft.length + token.length > 2000) return;
            onDraftChange(draft.slice(0, cursor) + token + draft.slice(cursor));
            setCaret(cursor + token.length);
            setDismissed(false);
            setHighlight(0);
            requestAnimationFrame(() => { message.current?.focus(); message.current?.setSelectionRange(cursor + token.length, cursor + token.length); });
          }}>@</button>
          <span>To {recipient?.label ?? "Boardroom"}</span>
        </div>
        <textarea ref={message} id={`${id}-message`} rows={2} maxLength={2000} value={draft}
          placeholder="Type @ to choose who receives your message" readOnly={pending || completed}
          aria-autocomplete="list" aria-controls={matches.length ? `${id}-mentions` : undefined}
          aria-activedescendant={matches.length ? `${id}-mention-${selected}` : undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          onChange={(event) => {
            onDraftChange(event.target.value);
            setCaret(event.target.selectionStart);
            setDismissed(false);
            setHighlight(0);
          }} onSelect={(event) => setCaret(event.currentTarget.selectionStart)} onBlur={() => setDismissed(true)}
          onKeyDown={(event) => {
            if (!matches.length) return;
            if (event.key === "ArrowDown" || event.key === "ArrowUp") {
              event.preventDefault();
              setHighlight((selected + (event.key === "ArrowDown" ? 1 : -1) + matches.length) % matches.length);
            } else if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              choose(matches[selected]);
            } else if (event.key === "Escape") {
              setDismissed(true);
            }
          }} />
        {matches.length > 0 && <ul id={`${id}-mentions`} className="mention-options" role="listbox" aria-label="Recipients">
          {matches.map((option, index) => <li key={option.id ?? "boardroom"} id={`${id}-mention-${index}`}
            role="option" aria-selected={index === selected} onPointerDown={(event) => event.preventDefault()}
            onClick={() => choose(option)}>{option.label}{option.role && <small>{option.role}</small>}</li>)}
        </ul>}
      </div>
      <div className="button-row composer-actions">
        <button type="submit" className="primary-button"
          disabled={pending || completed || matches.length > 0 || (submitLabel !== "Refresh session" && !draft.trim())}>
          {submitLabel}
        </button>
        {onDiscuss && <button type="button" disabled={pending || completed || matches.length > 0 || !draft.trim()}
          onClick={onDiscuss}>Discuss in boardroom</button>}
      </div>
      {status && <small role="status" className="muted" style={{ gridColumn: "1 / -1" }}>{status}</small>}
      {error && <small id={`${id}-error`} role="alert" style={{ gridColumn: "1 / -1" }}>{error}</small>}
    </form>
  );
}
