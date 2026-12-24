import type { Claim } from "../api/client";
import { moment } from "../format";
import { Icon } from "./Icon";

const TITLES: Record<Claim["messages"][number]["kind"], string> = {
  asked: "Question to the member",
  replied: "Answer from the member",
  referred: "Question to the medical adviser",
  advised: "Medical advice",
  questioned: "The member questions the decision",
};

export function MessagesPanel({ messages }: { messages: Claim["messages"] }) {
  if (messages.length === 0) return null;
  return (
    <section className="card rise">
      <div className="card-head">
        <h2>
          <Icon name="message" />
          Messages
        </h2>
      </div>
      <ol className="messages">
        {messages.map((message, index) => (
          <li key={index} className={`message-${message.kind}`}>
            <strong>{TITLES[message.kind]}</strong>
            <p>{message.text}</p>
            <p className="muted small">
              {message.author}, {moment(message.at)}
            </p>
          </li>
        ))}
      </ol>
    </section>
  );
}
