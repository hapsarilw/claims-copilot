import type { Claim } from "../api/client";

type Check = Claim["checks"][number];
const RESULT: Record<Check["result"], string> = { pass: "Pass", fail: "Fail", unclear: "Unclear" };

/** What needs the assessor's eye is open. The clauses that passed are one click away. */
export function ChecksPanel({ checks }: { checks: Check[] }) {
  const flagged = checks.filter((check) => check.result !== "pass");
  const passed = checks.filter((check) => check.result === "pass");

  return (
    <section>
      <h2>Policy checks</h2>
      {flagged.length > 0 && <CheckList checks={flagged} />}
      {passed.length > 0 && (
        <details className="passed">
          <summary>
            {passed.length} {flagged.length > 0 && "other "}
            {passed.length === 1 ? "clause" : "clauses"} passed
          </summary>
          <CheckList checks={passed} />
        </details>
      )}
    </section>
  );
}

function CheckList({ checks }: { checks: Check[] }) {
  return (
    <ul className="checks">
      {checks.map((check) => (
        // One clause can flag two items, so the clause alone is not a unique key.
        <li key={`${check.clause} ${check.summary}`}>
          <strong className={check.result}>{RESULT[check.result]}</strong>
          <div>
            <p>{check.summary}</p>
            <p className="clause">
              Clause {check.clause}: {check.clause_text}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}
