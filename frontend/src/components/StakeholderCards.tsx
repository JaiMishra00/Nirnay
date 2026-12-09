import type { Stakeholder } from "../types/session";

interface StakeholderCardsProps {
  stakeholders: Stakeholder[];
  recipientId: string | null;
  onRecipientChange: (id: string) => void;
}

export default function StakeholderCards({ stakeholders, recipientId, onRecipientChange }: StakeholderCardsProps) {
  return (
    <section className="stakeholder-section" aria-labelledby="stakeholder-heading">
      <h2 id="stakeholder-heading">Stakeholders</h2>
      {stakeholders.length === 0 ? <p className="muted">No stakeholders are listed.</p> : (
        <ul className="stakeholder-list">
          {stakeholders.map((person) => (
            <li key={person.id} data-speaker={person.id}>
              <button
                type="button"
                aria-pressed={recipientId === person.id}
                onClick={() => onRecipientChange(person.id)}
              >
                {person.portrait ? (
                  <img className="stakeholder-avatar" src={person.portrait} referrerPolicy="no-referrer" alt="" />
                ) : (
                  <span className="stakeholder-avatar" aria-hidden="true">
                    {person.displayName.trim().split(/\s+/).slice(0, 2).map((name) => name[0]).join("")}
                  </span>
                )}
                <strong>{person.displayName}</strong>
                <span className="stakeholder-role">{person.role}</span>
                {person.archetype && <span className="stakeholder-archetype">{person.archetype}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
