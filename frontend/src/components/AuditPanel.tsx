import type { AuditEvent } from "../api/client";
import { moment } from "../format";

const sentence = (action: string) => action.charAt(0).toUpperCase() + action.slice(1).replaceAll("_", " ");

export function AuditPanel({ events }: { events: AuditEvent[] }) {
  return (
    <section className="panel audit">
      <h2>Record</h2>
      <ol>
        {events.map((event, index) => (
          <li key={index}>
            <time dateTime={event.at}>{moment(event.at)}</time>
            <span>{event.actor}</span>
            <strong>{sentence(event.action)}</strong>
            <span>{event.detail}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
