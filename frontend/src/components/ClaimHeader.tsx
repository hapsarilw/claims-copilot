import type { Claim } from "../api/client";
import { Icon } from "./Icon";

const STATUS: Record<Claim["status"], string> = {
  open: "Open",
  approved: "Approved",
  waiting_for_member: "Waiting for member",
  referred: "Referred",
  rejected: "Rejected",
};

export function ClaimHeader({ claim }: { claim: Claim }) {
  const member = claim.fields.find((field) => field.name === "member_name")?.value ?? "Unknown member";
  const doubts = claim.open_doubts.length;
  const decided = claim.status !== "open";
  const hadDoubts = claim.fields.some((field) => field.doubt);
  // Confirming a field settles a Check lane that was about that field. Any other
  // reason, such as a medical question, stays on screen until someone decides.
  const ready = claim.lane === "Ready" || (claim.lane === "Check" && hadDoubts && doubts === 0);
  const initials = member
    .split(" ")
    .map((word) => word[0])
    .slice(0, 2)
    .join("");

  const steps = [
    { label: "Prepared by copilot", done: true },
    { label: doubts ? `${doubts} doubt${doubts > 1 ? "s" : ""} to resolve` : hadDoubts ? "Doubts resolved" : "No fields in doubt", done: doubts === 0 },
    { label: decided ? STATUS[claim.status] : "Your decision", done: decided },
  ];
  const current = steps.findIndex((step) => !step.done);

  return (
    <section className="hero card rise">
      <div className="hero-main">
        <span className="hero-avatar">{initials}</span>
        <div>
          <p className="eyebrow">Outpatient claim</p>
          <h1>
            {claim.id}
            <span className={`status status-${claim.status}`}>{STATUS[claim.status]}</span>
          </h1>
          <p className="hero-meta">
            <span>
              <strong>{member}</strong>
            </span>
            <span>{claim.plan} plan</span>
            <span>
              {claim.provider}, {claim.city}
            </span>
          </p>
        </div>
      </div>

      <div className="hero-side">
        {claim.status === "open" && (
          <p className={`lane lane-${ready ? "ready" : claim.lane.toLowerCase()}`}>
            <span className="lane-dot" aria-hidden="true" />
            <span>
              <strong>{ready ? "Ready for you" : `${claim.lane} lane`}</strong>
              <small>{ready ? "No open doubts" : claim.lane_reason}</small>
            </span>
          </p>
        )}
        <ol className="stepper" aria-label="Progress">
          {steps.map((step, index) => (
            <li key={step.label} className={step.done ? "done" : index === current ? "now" : ""} aria-current={index === current ? "step" : undefined}>
              <span className="step-dot">{step.done ? <Icon name="check" size={13} /> : index + 1}</span>
              {step.label}
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
