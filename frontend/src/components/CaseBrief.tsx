import { useState } from "react";
import type { StudentView } from "../types/session";
import { evidenceSourceLabel } from "./EvidenceViewer";

type CaseBriefProps = Pick<StudentView, "brief" | "publicDilemma" | "currentRound" | "releasedEvidence" | "status">;

export default function CaseBrief({ brief, publicDilemma, currentRound, releasedEvidence, status }: CaseBriefProps) {
  const [showEvidence, setShowEvidence] = useState(false);
  return (
    <section className="room-pane brief-pane" aria-labelledby="brief-heading">
      <div className="panel-bar">
        <h2 id="brief-heading">Case intelligence</h2>
        <div className="panel-switches" aria-label="Case intelligence views">
          <button type="button" aria-pressed={!showEvidence} onClick={() => setShowEvidence(false)}>Overview</button>
          <button type="button" aria-pressed={showEvidence} onClick={() => setShowEvidence(true)}>
            Evidence <span className="mono">{releasedEvidence.length}</span>
          </button>
        </div>
      </div>
      <div className="pane-body">
        {showEvidence ? (
          <>
            {releasedEvidence.length === 0 && <p className="muted">No evidence has been released.</p>}
            <div className="evidence-list">
              {releasedEvidence.map((fact) => (
                <details key={fact.id}>
                  <summary>{fact.title}</summary>
                  <p>{fact.text}</p>
                  <p className="muted">{evidenceSourceLabel(fact.source)}</p>
                </details>
              ))}
            </div>
          </>
        ) : (
          <>
            <h3>Case brief</h3>
            <p>{brief}</p>
            <h3>Central dilemma</h3>
            <p>{publicDilemma}</p>
            <h3>{status === "active" ? "Current round" : "Final round"}</h3>
            <p>{currentRound.brief}</p>
          </>
        )}
      </div>
    </section>
  );
}
