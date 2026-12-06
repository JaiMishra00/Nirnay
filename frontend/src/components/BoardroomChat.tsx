import type { StudentView } from "../types/session";

export default function BoardroomChat({ messages }: { messages: StudentView["chat"] }) {
  return (
    <section className="chat-section" aria-labelledby="chat-heading">
      <h2 id="chat-heading">Boardroom chat</h2>
      {messages.length === 0 ? (
        <p className="muted chat-timeline">No messages yet.</p>
      ) : (
        <ol className="chat-timeline" tabIndex={0} aria-label="Conversation">
          {messages.map((message) => (
            <li key={message.id}>
              <strong>{message.senderName}</strong>
              <p>{message.text}</p>
            </li>
          ))}
        </ol>
      )}
      <div className="composer">
        <label htmlFor="boardroom-message">Message to Boardroom</label>
        <textarea id="boardroom-message" rows={2} disabled placeholder="Messaging is coming in a later milestone." />
        <button className="primary-button" disabled>Send</button>
      </div>
    </section>
  );
}
