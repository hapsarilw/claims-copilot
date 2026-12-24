import { type FormEvent, useEffect, useRef, useState } from "react";
import type { Claim, Decision } from "../api/client";
import { moment, rupiah } from "../format";
import { Icon } from "./Icon";

type Props = { claim: Claim; busy: boolean; onDecide: (decision: Decision) => void };
type Written = Exclude<Decision["action"], "approve">;

const FORMS: Record<Written, { open: string; label: string; send: string }> = {
  ask: { open: "Ask the member", label: "What do you need from the member?", send: "Send question" },
  refer: { open: "Refer to medical adviser", label: "What is your medical question?", send: "Send to adviser" },
  reject: { open: "Reject", label: "Why is this claim rejected?", send: "Reject claim" },
};

export function DecisionPanel({ claim, busy, onDecide }: Props) {
  const [writing, setWriting] = useState<Written>();
  // True when the claim was open on arrival, so only a fresh decision is stamped with motion.
  const [wasOpen] = useState(claim.status === "open");
  const cameFrom = useRef<Written>(undefined);
  const doubts = claim.fields.filter((field) => field.is_open_doubt).map((field) => field.label.toLowerCase());

  function back() {
    cameFrom.current = writing;
    setWriting(undefined);
  }

  if (claim.decision) return <Outcome claim={claim} fresh={wasOpen} />;

  return (
    <section className="decision">
      <h2>Your decision</h2>
      {writing ? (
        <ReasonForm key={writing} action={writing} claim={claim} busy={busy} onDecide={onDecide} onBack={back} />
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
            {doubts.length > 0 && <Icon name="lock" />}
            Approve and pay {rupiah(claim.amount.payable)}
          </button>
          {doubts.length > 0 && (
            <button
              type="button"
              id="why-locked"
              className="link"
              onClick={() => document.querySelector<HTMLInputElement>("[data-doubt]")?.focus()}
            >
              Confirm the {doubts.join(", ")} to approve
            </button>
          )}
          {(Object.keys(FORMS) as Written[]).map((action) => (
            <button
              key={action}
              type="button"
              className={action === "reject" ? "danger" : undefined}
              disabled={busy}
              autoFocus={cameFrom.current === action}
              onClick={() => setWriting(action)}
            >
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
              <option key={`${check.clause} ${check.summary}`} value={check.clause}>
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
      <button type="submit" className={needsClause ? "primary danger" : "primary"} disabled={busy || !complete}>
        {FORMS[action].send}
      </button>
      <button type="button" onClick={onBack}>
        Back
      </button>
    </form>
  );
}

function Outcome({ claim, fresh }: { claim: Claim; fresh: boolean }) {
  const box = useRef<HTMLElement>(null);
  useEffect(() => {
    if (fresh) box.current?.focus(); // the button that was pressed is gone
  }, [fresh]);

  const { decision } = claim;
  if (!decision || claim.status === "open") return null;
  const { stamp, text } = {
    approved: { stamp: "Approved", text: `Finance will pay ${rupiah(claim.amount.payable)}.` },
    waiting_for_member: { stamp: "Asked", text: "Waiting for the member to answer." },
    referred: { stamp: "Referred", text: "Sent to the medical adviser." },
    rejected: { stamp: "Rejected", text: `Rejected under clause ${decision.clause}.` },
  }[claim.status];

  return (
    <section ref={box} tabIndex={-1} className={`outcome ${claim.status}`} aria-label="Decision">
      <p className={fresh ? "stamp fresh" : "stamp"}>{stamp}</p>
      <p>
        <strong>{text}</strong>
      </p>
      {decision.reason && <p>{decision.reason}</p>}
      <p className="small muted">
        {decision.decided_by}, {moment(decision.decided_at)}
      </p>
    </section>
  );
}
