import type { Claim } from "../api/client";

const RESULT = { pass: "Pass", fail: "Fail", unclear: "Unclear" };

export function ChecksPanel({ checks }: { checks: Claim["checks"] }) {
  return (
    <section>
      <h2>Policy checks</h2>
      <ul className="checks">
        {checks.map((check) => (
          <li key={check.clause}>
            <strong className={check.result}>{RESULT[check.result]}</strong>
            {/* A failed check shows its clause straight away. */}
            <details open={check.result !== "pass"}>
              <summary>
                {check.summary} <span className="clause">Clause {check.clause}</span>
              </summary>
              <blockquote>{check.clause_text}</blockquote>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}
