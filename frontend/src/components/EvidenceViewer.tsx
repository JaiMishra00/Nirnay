import { useEffect, useId, useRef } from "react";
import type { EvidenceSource, ReleasedEvidence } from "../types/session";

export function evidenceSourceLabel({ label, page }: EvidenceSource) {
  return page === undefined ? label : `${label} · p. ${page}`;
}

export default function EvidenceViewer({ evidence, onClose }: {
  evidence: ReleasedEvidence;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const element = dialog.current;
    if (element && !element.open) element.showModal();
  }, []);

  return (
    <dialog ref={dialog} className="room-pane" aria-labelledby={titleId} onClose={onClose}
      style={{ maxWidth: "min(32rem, 85vw)" }}>
      <h2 id={titleId}>{evidence.title}</h2>
      <p>{evidence.text}</p>
      <p className="muted">{evidenceSourceLabel(evidence.source)}</p>
      <form method="dialog">
        <button type="submit">Close evidence</button>
      </form>
    </dialog>
  );
}
