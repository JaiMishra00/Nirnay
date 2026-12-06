import type { StudentView } from "../types/session";

type CaseBriefProps = Pick<StudentView, "brief" | "publicDilemma" | "currentRound" | "releasedEvidence">;

export default function CaseBrief({ brief, publicDilemma, currentRound, releasedEvidence }: CaseBriefProps) {
  return (
    <section className="room-pane brief-pane" aria-labelledby="brief-heading">
      <h2 id="brief-heading">Case brief</h2>
      <p>{brief}</p>
      <h3>Current dilemma</h3>
      <p>{publicDilemma}</p>
      <p>{currentRound.brief}</p>
      <h3>Released evidence</h3>
      {releasedEvidence.length === 0 && <p className="muted">No evidence has been released.</p>}
      <div className="evidence-list">
        {releasedEvidence.map((fact) => (
          <details key={fact.id}>
            <summary>{fact.title}</summary>
            <p>{fact.text}</p>
            <p className="muted">{fact.source.label}{fact.source.page && ` · p. ${fact.source.page}`}</p>
          </details>
        ))}
      </div>
    </section>
  );
}
