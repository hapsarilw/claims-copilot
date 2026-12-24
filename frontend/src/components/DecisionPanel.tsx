import { type FormEvent, useState } from "react";
import type { Claim, Decision } from "../api/client";
import { moment, rupiah } from "../format";

type Props = { claim: Claim; busy: boolean; onDecide: (decision: Decision) => void };
type Written = Exclude<Decision["action"], "approve">;

const FORMS: Record<Written, { open: string; label: string; send: string }> = {
  ask: { open: "Ask the member", label: "What do you need from the member?", send: "Send question" },
  refer: { open: "Refer to medical adviser", label: "What is your medical question?", send: "Send to adviser" },
  reject: { open: "Reject", label: "Why is this claim rejected?", send: "Reject claim" },
};

export function DecisionPanel({ claim, busy, onDecide }: Props) {
  const [writing, setWriting] = useState<Written>();
  const doubts = claim.fields.filter((field) => field.is_open_doubt).map((field) => field.label.toLowerCase());

  return (
    <section>
      <h2>Your decision</h2>
      {claim.decision ? (
        <Outcome claim={claim} />
      ) : writing ? (
        <ReasonForm key={writing} action={writing} claim={claim} busy={busy} onDecide={onDecide} onBack={() => setWriting(undefined)} />
      ) : (
        <div className="actions">
          {/* This lock only guides the assessor. The real one is in backend/app/guards.py. */}
          <button
            type="button"
            className="primary"
            disabled={busy || doubts.length > 0}
            aria-describedby={doubts.length ? "why-locked" : undefined}
            onClick={() => onDecide({ action: "approve" })}
          >
            Approve and pay
          </button>
          {doubts.length > 0 && (
            <p id="why-locked" className="small warn">
              Confirm the {doubts.join(", ")} to approve.
            </p>
          )}
          {(Object.keys(FORMS) as Written[]).map((action) => (
            <button key={action} type="button" disabled={busy} onClick={() => setWriting(action)}>
              {FORMS[action].open}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

type ReasonProps = Props & { action: Written; onBack: () => void };

function ReasonForm({ action, claim, busy, onDecide, onBack }: ReasonProps) {
  const [reason, setReason] = useState("");
  const [clause, setClause] = useState("");
  const needsClause = action === "reject";
  const complete = reason.trim() !== "" && (!needsClause || clause !== "");

  function submit(event: FormEvent) {
    event.preventDefault();
    onDecide({ action, reason, clause: needsClause ? clause : null });
  }

  return (
    <form className="actions" onSubmit={submit}>
      {needsClause && (
        <label>
          Policy clause
          <select value={clause} onChange={(event) => setClause(event.target.value)} autoFocus>
            <option value="">Choose a clause</option>
            {claim.checks.map((check) => (
              <option key={check.clause} value={check.clause}>
                {check.clause}: {check.summary}
              </option>
            ))}
          </select>
        </label>
      )}
      <label>
        {FORMS[action].label}
        <textarea rows={4} value={reason} onChange={(event) => setReason(event.target.value)} autoFocus={!needsClause} />
      </label>
      <button type="submit" className="primary" disabled={busy || !complete}>
        {FORMS[action].send}
      </button>
      <button type="button" onClick={onBack}>
        Back
      </button>
    </form>
  );
}

function Outcome({ claim }: { claim: Claim }) {
  const { decision } = claim;
  if (!decision) return null;
  const heading = {
    open: "",
    approved: `Approved. Finance will pay ${rupiah(claim.amount.payable)}.`,
    waiting_for_member: "Waiting for the member.",
    referred: "Sent to the medical adviser.",
    rejected: `Rejected under clause ${decision.clause}.`,
  }[claim.status];

  return (
    <div className="outcome" role="status">
      <strong>{heading}</strong>
      {decision.reason && <p>{decision.reason}</p>}
      <p className="muted">
        {decision.decided_by}, {moment(decision.decided_at)}
      </p>
    </div>
  );
}
