import type { Stakeholder } from "../types/session";

export default function StakeholderCards({ stakeholders }: { stakeholders: Stakeholder[] }) {
  return (
    <section className="stakeholder-section" aria-labelledby="stakeholder-heading">
      <h2 id="stakeholder-heading">Stakeholders</h2>
      {stakeholders.length === 0 ? <p className="muted">No stakeholders are listed.</p> : (
        <ul className="stakeholder-list">
          {stakeholders.map((person) => (
            <li key={person.id}>
              {person.portrait ? (
                <img className="stakeholder-avatar" src={person.portrait} alt="" />
              ) : (
                <span className="stakeholder-avatar" aria-hidden="true">
                  {person.displayName.trim().split(/\s+/).slice(0, 2).map((name) => name[0]).join("")}
                </span>
              )}
              <strong>{person.displayName}</strong>
              <span className="muted">{person.role}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
