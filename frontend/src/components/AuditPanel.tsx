import type { AuditEvent } from "../api/client";
import { moment } from "../format";
import { Icon } from "./Icon";

const sentence = (action: string) => action.charAt(0).toUpperCase() + action.slice(1).replaceAll("_", " ");
const initials = (name: string) =>
  name
    .split(" ")
    .map((word) => word[0])
    .slice(0, 2)
    .join("");

export function AuditPanel({ events }: { events: AuditEvent[] }) {
  return (
    <section className="card rise audit">
      <div className="card-head">
        <h2>
          <Icon name="clock" />
          Record
        </h2>
        <span className="muted small">Rows are added, never changed</span>
      </div>
      <ol className="timeline">
        {events.map((event, index) => (
          <li key={index} className={`event event-${event.action}`}>
            <span className="event-dot" aria-hidden="true" />
            <div className="event-body">
              <p>
                <strong>{sentence(event.action)}</strong>
                <span className="event-detail">{event.detail}</span>
              </p>
              <p className="event-meta">
                <span className={event.actor === "Copilot" ? "mini-avatar bot" : "mini-avatar"}>
                  {event.actor === "Copilot" ? <Icon name="sparkle" size={11} /> : initials(event.actor)}
                </span>
                {event.actor}
                <span aria-hidden="true">·</span>
                <time dateTime={event.at}>{moment(event.at)}</time>
              </p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
