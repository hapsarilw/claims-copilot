import { type FormEvent, useState } from "react";
import { type MemberClaim, myClaim, writeMessage } from "../api/client";
import { Icon } from "../components/Icon";
import { MemberShell } from "../components/MemberShell";
import { Problem } from "../components/Problem";
import { day, rupiah, weekday } from "../format";
import { useLoad } from "../useLoad";

const BACK = { href: "/member", label: "Back to my claims" };

function headline(claim: MemberClaim): [title: string, text: string] {
  switch (claim.status) {
    case "received":
      return ["We have your claim", "We will read your documents and check them against your policy."];
    case "checking":
      return ["We are checking your claim", "You don't need to do anything now."];
    case "needs_reply":
      return ["We need an answer from you", "Your claim waits until you reply."];
    case "rejected":
      return ["We can't pay this claim", "The reason is below. You can ask us to look again."];
    case "approved":
      return claim.expected_on
        ? [`${rupiah(claim.payable)} is on its way`, `Expected by ${day(claim.expected_on)}, to your account ending ${claim.account_ending}.`]
        : ["There is nothing to pay on this claim", "Your policy does not cover the items on this bill."];
  }
}

export function MemberStatus({ claimId }: { claimId: string }) {
  const { data: claim, setData, error, setError, reload } = useLoad(() => myClaim(claimId), [claimId]);
  const [asking, setAsking] = useState(false);

  if (!claim) {
    return (
      <MemberShell title="Your claim" back={BACK}>
        {error ? <Problem text={error} onRetry={reload} /> : <p role="status">Loading your claim</p>}
      </MemberShell>
    );
  }

  async function write(text: string) {
    try {
      setData(await writeMessage(claimId, text));
      setAsking(false);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Something went wrong.");
    }
  }

  const [title, text] = headline(claim);
  const decided = claim.status === "approved" || claim.status === "rejected";

  return (
    <MemberShell title={title} back={BACK}>
      <div>
        <h1>{title}</h1>
        <p className="muted">{text}</p>
      </div>
      {error && <Problem text={error} onClose={() => setError(undefined)} />}

      {claim.status === "needs_reply" && (
        <section className="ask">
          <h2>Our question</h2>
          <p>{claim.question}</p>
          <WriteForm label="Your answer" send="Send answer" onSend={write} />
        </section>
      )}

      <Steps claim={claim} />

      {claim.status === "approved" && (
        <section className="sum">
          <h2>How we worked it out</h2>
          <table>
            <tbody>
              <tr>
                <th scope="row">Your bill</th>
                <td>{claim.billed.toLocaleString("en-US")}</td>
              </tr>
              {claim.deductions.map((part) => (
                <tr key={part.label}>
                  <th scope="row">{part.label}</th>
                  <td>-{part.amount.toLocaleString("en-US")}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <th scope="row">We pay you</th>
                <td>{rupiah(claim.payable)}</td>
              </tr>
            </tfoot>
          </table>
          {claim.notes.map((note) => (
            <p key={note} className="small">
              {note}
            </p>
          ))}
        </section>
      )}
      {claim.status === "rejected" && claim.reason && (
        <section className="sum">
          <h2>Why</h2>
          <p>{claim.reason}</p>
        </section>
      )}

      {decided && (
        <div className="member-end">
          {claim.questioned ? (
            <p role="status">
              <strong>We have your question.</strong> An assessor will look at the decision again.
            </p>
          ) : asking ? (
            <WriteForm label="What should we look at again?" send="Send question" onSend={write} />
          ) : (
            <button type="button" className="big" onClick={() => setAsking(true)}>
              Question this decision
            </button>
          )}
          <p className="muted small">Decided by {claim.decided_by}, claims team</p>
        </div>
      )}
    </MemberShell>
  );
}

function Steps({ claim }: { claim: MemberClaim }) {
  const decided = claim.status === "approved" || claim.status === "rejected";
  const started = claim.status !== "received";
  const steps = [
    { name: "Received", done: true, when: weekday(claim.received_at) },
    { name: claim.status === "needs_reply" ? "Waiting for your answer" : "Being checked", done: started, when: "" },
    { name: claim.status === "rejected" ? "Not approved" : "Approved", done: decided, when: claim.decided_at ? weekday(claim.decided_at) : "" },
    ...(claim.status === "rejected" || (decided && !claim.expected_on)
      ? []
      : [{ name: "Paid", done: false, when: claim.expected_on ? `by ${weekday(claim.expected_on)}` : "" }]),
  ];
  const now = steps.filter((step) => step.done).length - 1;
  return (
    <ol className="steps" aria-label="Progress">
      {steps.map((step, index) => (
        <li key={step.name} className={step.done ? "done" : undefined} aria-current={index === now ? "step" : undefined}>
          <span className="step-mark" aria-hidden="true">
            {step.done && <Icon name="check" size={11} />}
          </span>
          <span>{step.name}</span>
          <span className="muted">{step.when}</span>
        </li>
      ))}
    </ol>
  );
}

function WriteForm({ label, send, onSend }: { label: string; send: string; onSend: (text: string) => Promise<void> }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    await onSend(text);
    setBusy(false);
  }

  return (
    <form className="actions" onSubmit={submit}>
      <label>
        {label}
        <textarea rows={3} maxLength={2000} value={text} onChange={(event) => setText(event.target.value)} autoFocus />
      </label>
      <button type="submit" className="primary big" disabled={busy || !text.trim()}>
        {send}
      </button>
    </form>
  );
}
