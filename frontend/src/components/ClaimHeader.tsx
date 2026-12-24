import type { Claim } from "../api/client";

const DECIDED: Record<Exclude<Claim["status"], "open">, string> = {
  approved: "Approved",
  waiting_for_member: "Waiting for the member",
  referred: "With the medical adviser",
  rejected: "Rejected",
};

export function ClaimHeader({ claim }: { claim: Claim }) {
  const member = claim.fields.find((field) => field.name === "member_name")?.value ?? "Unknown member";

  return (
    <div className="claim-head">
      <div>
        <h1>Claim {claim.id}</h1>
        <p>
          {member}, {claim.plan} plan. Outpatient visit at {claim.provider}, {claim.city}
        </p>
      </div>
      <Notice claim={claim} />
    </div>
  );
}

function Notice({ claim }: { claim: Claim }) {
  if (claim.status !== "open") return <p className="notice">{DECIDED[claim.status]}</p>;

  // Confirming a field settles a Check lane that was about that field. Any other
  // reason, such as a medical question, stays on screen until someone decides.
  const settled = claim.open_doubts.length === 0 && claim.fields.some((field) => field.doubt);
  if (claim.lane === "Ready" || (claim.lane === "Check" && settled)) {
    return (
      <p className="notice">
        <strong>No open doubts:</strong> ready for your decision
      </p>
    );
  }
  return (
    <p className="notice doubt">
      <strong>{claim.lane} lane:</strong> {claim.lane_reason}
    </p>
  );
}
