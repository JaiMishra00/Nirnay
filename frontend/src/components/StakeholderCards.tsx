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
            <li key={person.id} style={{ padding: 0, border: 0 }}>
              <button
                type="button"
                aria-pressed={recipientId === person.id}
                className={recipientId === person.id ? "primary-button" : undefined}
                onClick={() => onRecipientChange(person.id)}
                style={{ display: "grid", justifyItems: "center", alignContent: "start", gap: "0.3rem",
                  width: "100%", flex: 1, padding: "0.75rem 0.3rem", overflowWrap: "anywhere" }}
              >
                {person.portrait ? (
                  <img className="stakeholder-avatar" src={person.portrait} alt="" />
                ) : (
                  <span className="stakeholder-avatar" aria-hidden="true">
                    {person.displayName.trim().split(/\s+/).slice(0, 2).map((name) => name[0]).join("")}
                  </span>
                )}
                <strong>{person.displayName}</strong>
                <span style={{ fontWeight: "normal" }}>{person.role}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
