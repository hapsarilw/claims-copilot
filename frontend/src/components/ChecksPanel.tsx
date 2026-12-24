import type { Claim } from "../api/client";
import { Icon, type IconName } from "./Icon";

const RESULT: Record<Claim["checks"][number]["result"], { label: string; icon: IconName }> = {
  pass: { label: "Pass", icon: "check" },
  fail: { label: "Fail", icon: "x" },
  unclear: { label: "Unclear", icon: "alert" },
};

export function ChecksPanel({ checks }: { checks: Claim["checks"] }) {
  const passed = checks.filter((check) => check.result === "pass").length;

  return (
    <section className="card rise">
      <div className="card-head">
        <h2>
          <Icon name="shield" />
          Policy checks
        </h2>
        <span className="count">
          {passed}/{checks.length} pass
        </span>
      </div>

      <ul className="checks">
        {checks.map((check) => (
          <li key={check.clause} className={`check check-${check.result}`}>
            {/* A failed check shows its clause straight away. */}
            <details open={check.result !== "pass"}>
              <summary>
                <span className={`result result-${check.result}`}>
                  <Icon name={RESULT[check.result].icon} size={13} />
                  {RESULT[check.result].label}
                </span>
                <span className="check-text">{check.summary}</span>
                <span className="clause">§ {check.clause}</span>
                <span className="turn">
                  <Icon name="chevron" size={14} />
                </span>
              </summary>
              <blockquote>{check.clause_text}</blockquote>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}
