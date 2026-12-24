import { type FormEvent, useState } from "react";
import { type Advice, type Claim, type Page, getClaim, listReferrals, sendAdvice } from "../api/client";
import { DocumentPanel } from "../components/DocumentPanel";
import { Icon } from "../components/Icon";
import { Problem } from "../components/Problem";
import { Shell } from "../components/Shell";
import { day, moment } from "../format";
import { Link } from "../router";
import { useLoad } from "../useLoad";

const ANSWERS: { value: Advice["answer"]; label: string }[] = [
  { value: "necessary", label: "Yes, it was necessary" },
  { value: "not_necessary", label: "No, it was not" },
  { value: "more_information", label: "I need more information" },
];

/** Without a claim in the address, the question that waited longest is shown. */
export function ReferralPage({ claimId }: { claimId?: string }) {
  const { data: waiting, error, reload } = useLoad(listReferrals, []);
  const [answered, setAnswered] = useState<string>();
  const row = claimId ? waiting?.find(({ id }) => id === claimId) : waiting?.[0];

  return (
    <Shell who="adviser" title="Referrals">
      <main className="content">
        {error && <Problem text={error} onRetry={reload} />}
        {answered && (
          <p className="banner sent" role="status">
            <Icon name="check" />
            Your answer on {answered} went to Bima.
          </p>
        )}

        {waiting && waiting.length > 1 && (
          <nav className="filters" aria-label="Questions">
            {waiting.map(({ id }) => (
              <Link key={id} href={`/referrals/${id}`} className="chip" aria-current={id === row?.id ? "page" : undefined}>
                {id}
              </Link>
            ))}
          </nav>
        )}

        {row ? (
          <Question
            key={row.id}
            claimId={row.id}
            question={row.question}
            sent={`sent by ${row.sent_by} on ${moment(row.sent_at)}`}
            onAnswered={() => {
              setAnswered(row.id);
              void reload();
            }}
          />
        ) : (
          waiting && (
            <section className="card nothing">
              <h1>{claimId ? `${claimId} is not waiting for advice` : "No questions are waiting"}</h1>
              <p className="muted">A question appears here when an assessor refers a claim.</p>
              {claimId && waiting.length > 0 && <Link href="/referrals">See the questions that are waiting</Link>}
            </section>
          )
        )}
      </main>
    </Shell>
  );
}

function Question({ claimId, question, sent, onAnswered }: { claimId: string; question: string; sent: string; onAnswered: () => void }) {
  const { data: claim, error, setError, reload } = useLoad(() => getClaim(claimId), [claimId]);
  const [page, setPage] = useState<Page>("summary");
  const [answer, setAnswer] = useState<Advice["answer"]>();
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!answer) return;
    setBusy(true);
    try {
      await sendAdvice(claimId, { answer, reason });
      onAnswered();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
    <>
      <div>
        <p className="muted">
          Claim {claimId}, {sent}
        </p>
        <h1 className="question">{question}</h1>
      </div>
      {error && <Problem text={error} onRetry={claim ? undefined : reload} onClose={claim ? () => setError(undefined) : undefined} />}

      {claim && (
        <div className="two-columns wide-left">
          <div className="stack">
            <Evidence claim={claim} />
            <DocumentPanel documents={claim.documents} page={page} onPage={setPage} />
          </div>
          <form className="card rise actions answer" onSubmit={submit}>
            <h2>Your answer</h2>
            <fieldset>
              <legend>Choose one</legend>
              {ANSWERS.map(({ value, label }) => (
                <label key={value} className="choice">
                  <input type="radio" name="answer" value={value} checked={answer === value} onChange={() => setAnswer(value)} />
                  {label}
                </label>
              ))}
            </fieldset>
            <label>
              Reason for the record
              <textarea rows={4} maxLength={2000} value={reason} onChange={(event) => setReason(event.target.value)} />
            </label>
            <button type="submit" className="primary big" disabled={busy || !answer || !reason.trim()}>
              Send answer to Bima
            </button>
            <p className="muted small">Bima makes the claim decision. Your answer stays on the claim record.</p>
          </form>
        </div>
      )}
    </>
  );
}

function Evidence({ claim }: { claim: Claim }) {
  const value = (name: string) => claim.fields.find((field) => field.name === name)?.value ?? "not read";
  const clause = claim.checks.find((check) => check.clause === "9.1");
  const repeated = claim.medical.filter((test) => test.earlier_on);
  const unusual = claim.medical.filter((test) => !test.usual);

  return (
    <section className="card rise evidence">
      <h2>Evidence</h2>
      <p>
        <strong>Diagnosis:</strong> {value("diagnosis")} ({value("diagnosis_code")}). <strong>Treatment:</strong> {value("medicines")}.
      </p>

      {repeated.map((test) => (
        <div key={test.test} className="compare">
          <div>
            <span className="muted">First time, {day(test.earlier_on!)}</span>
            <strong>{test.test}</strong>
            <span>On an earlier claim from this member. Its report is not part of this claim.</span>
          </div>
          <div>
            <span className="muted">Second time, {test.on ? day(test.on) : "date not confirmed"}</span>
            <strong>{test.test}</strong>
            <span>
              {test.days} {test.days === 1 ? "day" : "days"} later, on this claim.
            </span>
          </div>
        </div>
      ))}
      {unusual.length > 0 && (
        <p className="note">
          {unusual.map((test) => test.test).join(", ")} {unusual.length === 1 ? "does" : "do"} not usually go with this diagnosis.
        </p>
      )}

      {clause && (
        <p>
          <strong>Policy clause 9.1.</strong> {clause.clause_text}
        </p>
      )}
      <p className="muted">
        <strong>What the copilot does:</strong> it compares dates and a list of usual tests. It does not judge medical need.
      </p>
    </section>
  );
}
