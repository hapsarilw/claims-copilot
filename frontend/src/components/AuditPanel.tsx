import type { AuditEvent } from "../api/client";
import { moment } from "../format";

const sentence = (action: string) => action.charAt(0).toUpperCase() + action.slice(1).replaceAll("_", " ");

export function AuditPanel({ events }: { events: AuditEvent[] }) {
  return (
    <section>
      <h2>Record</h2>
      <ol className="record">
        {events.map((event, index) => (
          <li key={index}>
            <time dateTime={event.at}>{moment(event.at)}</time>
            <div>
              <p>
                <strong>{sentence(event.action)}</strong> by {event.actor}
              </p>
              <p className="muted">{event.detail}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
