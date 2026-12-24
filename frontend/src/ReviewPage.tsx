import { useState } from "react";
import type { Page } from "./api/client";
import { AmountPanel } from "./components/AmountPanel";
import { AuditPanel } from "./components/AuditPanel";
import { ChecksPanel } from "./components/ChecksPanel";
import { DecisionPanel } from "./components/DecisionPanel";
import { DocumentPanel } from "./components/DocumentPanel";
import { FieldsPanel } from "./components/FieldsPanel";
import { useClaim } from "./useClaim";

export function ReviewPage({ claimId }: { claimId: string }) {
  const { claim, audit, error, busy, confirm, decide } = useClaim(claimId);
  const [page, setPage] = useState<Page>("receipt");

  if (!claim) {
    return (
      <main className="empty" role={error ? "alert" : "status"}>
        {error ?? "Loading the claim"}
      </main>
    );
  }

  const member = claim.fields.find((field) => field.name === "member_name")?.value ?? "Unknown member";
  const hasDoubts = claim.open_doubts.length > 0;

  return (
    <>
      <header className="top">
        <strong>Claims copilot</strong>
        <span>Bima Prakoso, assessor</span>
      </header>

      <main>
        <div className="title">
          <div>
            <h1>Claim {claim.id}</h1>
            <p>
              {member}, {claim.plan} plan. Outpatient visit at {claim.provider}, {claim.city}
            </p>
          </div>
          {claim.status === "open" && (
            <p className={hasDoubts ? "notice doubt" : "notice"}>
              {hasDoubts ? (
                <>
                  <strong>{claim.lane} lane:</strong> {claim.lane_reason}
                </>
              ) : (
                <>
                  <strong>No open doubts:</strong> ready for your decision
                </>
              )}
            </p>
          )}
        </div>

        {error && (
          <p className="notice refused" role="alert">
            {error}
          </p>
        )}

        <div className="columns">
          <DocumentPanel documents={claim.documents} page={page} onPage={setPage} />
          <div className="panel">
            <FieldsPanel fields={claim.fields} canEdit={claim.status === "open" && !busy} onConfirm={confirm} onPage={setPage} />
            <ChecksPanel checks={claim.checks} />
          </div>
          <div className="panel">
            <AmountPanel amount={claim.amount} />
            <DecisionPanel claim={claim} busy={busy} onDecide={decide} />
          </div>
        </div>

        <AuditPanel events={audit} />
      </main>
    </>
  );
}
