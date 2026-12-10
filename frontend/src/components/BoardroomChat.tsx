import { useEffect, useRef, useState, type ReactNode } from "react";
import type { ChatMessage, ModelMode, ReleasedEvidence } from "../types/session";
import EvidenceViewer, { evidenceSourceLabel } from "./EvidenceViewer";

export default function BoardroomChat({ messages, releasedEvidence, modelMode, studentName, children }: {
  messages: ChatMessage[];
  releasedEvidence: ReleasedEvidence[];
  modelMode?: ModelMode;
  studentName: string;
  children: ReactNode;
}) {
  const timeline = useRef<HTMLOListElement>(null);
  const [openFactId, setOpenFactId] = useState<string | null>(null);
  const evidenceById = new Map(releasedEvidence.map((fact) => [fact.id, fact]));
  const openFact = openFactId ? evidenceById.get(openFactId) : undefined;

  useEffect(() => {
    const list = timeline.current;
    if (list) list.scrollTop = list.scrollHeight;
  }, [messages]);

  return (
    <section className="chat-section" aria-labelledby="chat-heading">
      <div className="chat-header">
        <h2 id="chat-heading">Boardroom</h2>
        {modelMode === "fake" && <small className="muted">Fake model mode</small>}
        {modelMode === "ollama" && <small className="muted">Local model · Ollama</small>}
        {modelMode === "openai" && <small className="muted">OpenAI model</small>}
        {modelMode === "gemini" && <small className="muted">Gemini model</small>}
        {modelMode === "anthropic" && <small className="muted">Claude model</small>}
        {modelMode === "cline" && <small className="muted">Cline model</small>}
      </div>
      {messages.length === 0 ? (
        <p className="muted chat-timeline">No messages yet.</p>
      ) : (
        <ol className="chat-timeline" ref={timeline} tabIndex={0} aria-label="Conversation" role="log">
          {messages.map((message) => (
            <li key={message.id} data-speaker={message.stakeholderId ?? "student"}>
              <strong>{message.stakeholderId ? message.senderName : studentName || message.senderName}</strong>
              <p style={{ whiteSpace: "pre-line" }}>{message.text}</p>
              {message.citations.length > 0 && (
                <div className="button-row" aria-label="Cited evidence" style={{ marginTop: "0.4rem" }}>
                  {message.citations.map(({ factId, source }) => {
                    const evidence = evidenceById.get(factId);
                    const label = evidenceSourceLabel(source);
                    return evidence ? (
                      <button type="button" key={factId} aria-label={`Open ${evidence.title}, ${label}`}
                        onClick={() => setOpenFactId(factId)}>{label}</button>
                    ) : <small key={factId}>{label}</small>;
                  })}
                </div>
              )}
            </li>
          ))}
        </ol>
      )}
      {children}
      {openFact && <EvidenceViewer evidence={openFact} onClose={() => setOpenFactId(null)} />}
    </section>
  );
}
