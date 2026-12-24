import { type FormEvent, useState } from "react";
import type { Claim, Decision } from "../api/client";
import { moment, rupiah } from "../format";
import { Link } from "../router";
import { Icon, type IconName } from "./Icon";

type Props = { claim: Claim; busy: boolean; onDecide: (decision: Decision) => void; onReopen: () => void };
type Written = Exclude<Decision["action"], "approve">;

const FORMS: Record<Written, { open: string; label: string; send: string; icon: IconName }> = {
  ask: { open: "Ask the member", label: "What do you need from the member?", send: "Send question", icon: "message" },
  refer: { open: "Refer to medical adviser", label: "What is your medical question?", send: "Send to adviser", icon: "share" },
  reject: { open: "Reject", label: "Why is this claim rejected?", send: "Reject claim", icon: "x" },
};

export function DecisionPanel({ claim, busy, onDecide, onReopen }: Props) {
  const [writing, setWriting] = useState<Written>();
  const doubts = claim.fields.filter((field) => field.is_open_doubt).map((field) => field.label.toLowerCase());

  const lock = doubts.length
    ? `Confirm the ${doubts.join(", ")} to approve.`
    : claim.amount.payable <= 0
      ? "This claim pays Rp 0, so there is nothing to approve. Reject it, or ask the member."
      : undefined;

  return (
    <section className="card rise decision">
      <div className="card-head">
        <h2>
          <Icon name="check" />
          Your decision
        </h2>
      </div>
      {claim.decision ? (
        <Outcome claim={claim} busy={busy} onReopen={onReopen} />
      ) : writing ? (
        <ReasonForm key={writing} action={writing} claim={claim} busy={busy} onDecide={onDecide} onBack={() => setWriting(undefined)} />
      ) : (
        <div className="actions swap">
          {/* This lock only guides the assessor. The real one is in backend/app/guards.py. */}
          <button
            type="button"
            className="primary big"
            disabled={busy || lock !== undefined}
            aria-describedby={lock && "why-locked"}
            onClick={() => onDecide({ action: "approve" })}
          >
            <Icon name={lock ? "lock" : "check"} />
            Approve and pay
          </button>
          {lock && (
            <p id="why-locked" className="hint warn">
              <Icon name="lock" size={14} />
              {lock}
            </p>
          )}
          <div className="divider">
            <span>or</span>
          </div>
          {(Object.keys(FORMS) as Written[]).map((action) => (
            <button
              key={action}
              type="button"
              className={action === "reject" ? "ghost danger" : "ghost"}
              disabled={busy}
              onClick={() => setWriting(action)}
            >
              <Icon name={FORMS[action].icon} />
              {FORMS[action].open}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

type ReasonProps = Omit<Props, "onReopen"> & { action: Written; onBack: () => void };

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
    <form className="actions swap" onSubmit={submit}>
      <button type="button" className="link back" onClick={onBack}>
        <Icon name="arrowLeft" size={14} />
        Back
      </button>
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
      <button type="submit" className={action === "reject" ? "primary big danger" : "primary big"} disabled={busy || !complete}>
        <Icon name={FORMS[action].icon} />
        {FORMS[action].send}
      </button>
    </form>
  );
}

const OUTCOME: Record<Claim["status"], IconName> = {
  received: "clock",
  open: "clock",
  approved: "check",
  waiting_for_member: "message",
  referred: "share",
  rejected: "x",
};

function Outcome({ claim, busy, onReopen }: Pick<Props, "claim" | "busy" | "onReopen">) {
  const { decision } = claim;
  if (!decision) return null;
  const heading = {
    received: "",
    open: "",
    approved: `Approved. Finance will pay ${rupiah(claim.amount.payable)}.`,
    waiting_for_member: "Waiting for the member.",
    referred: "Sent to the medical adviser.",
    rejected: `Rejected under clause ${decision.clause}.`,
  }[claim.status];

  return (
    <div className={`outcome outcome-${claim.status}`} role="status">
      <span className="outcome-badge">
        <Icon name={OUTCOME[claim.status]} size={28} />
      </span>
      <strong>{heading}</strong>
      {decision.reason && <p>{decision.reason}</p>}
      <p className="muted small">
        {decision.decided_by}, {moment(decision.decided_at)}
      </p>
      {claim.status === "referred" && <Link href={`/referrals/${claim.id}`}>See the question to the adviser</Link>}
      {claim.questioned && (
        <button type="button" disabled={busy} onClick={onReopen}>
          Open this claim again
        </button>
      )}
    </div>
  );
}
