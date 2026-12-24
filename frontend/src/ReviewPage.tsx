import { useState } from "react";
import type { Page } from "./api/client";
import { AmountPanel } from "./components/AmountPanel";
import { AuditPanel } from "./components/AuditPanel";
import { ChecksPanel } from "./components/ChecksPanel";
import { ClaimHeader } from "./components/ClaimHeader";
import { DecisionPanel } from "./components/DecisionPanel";
import { DocumentPanel } from "./components/DocumentPanel";
import { FieldsPanel } from "./components/FieldsPanel";
import { Icon } from "./components/Icon";
import { Shell } from "./components/Shell";
import { useClaim } from "./useClaim";

export function ReviewPage({ claimId }: { claimId: string }) {
  const { claim, audit, error, busy, confirm, decide, dismiss, reload } = useClaim(claimId);
  const [page, setPage] = useState<Page>("receipt");

  if (!claim) {
    return (
      <Shell
        band={
          <div className="claim-head">
            <h1>Claim {claimId}</h1>
          </div>
        }
      >
        {error ? (
          <div className="message" role="alert">
            <p>{error}</p>
            <button type="button" onClick={reload}>
              Try again
            </button>
          </div>
        ) : (
          <p role="status">Loading the claim</p>
        )}
      </Shell>
    );
  }

  function showPage(next: Page) {
    setPage(next);
    // On a narrow screen the document is above the fields, out of sight.
    document.getElementById("documents")?.scrollIntoView({ block: "nearest" });
  }

  return (
    <Shell band={<ClaimHeader claim={claim} />}>
      {error && (
        <div className="message" role="alert">
          <p>{error}</p>
          <button type="button" className="plain" aria-label="Close message" onClick={dismiss}>
            <Icon name="close" />
          </button>
        </div>
      )}

      <div className="desk">
        <DocumentPanel documents={claim.documents} page={page} onPage={setPage} />
        <div className="sheet">
          <FieldsPanel fields={claim.fields} canEdit={claim.status === "open" && !busy} onConfirm={confirm} onPage={showPage} />
          <ChecksPanel checks={claim.checks} />
          <AuditPanel events={audit} />
        </div>
        <aside className="slip" aria-label="Payment and decision">
          <AmountPanel amount={claim.amount} />
          <DecisionPanel claim={claim} busy={busy} onDecide={decide} />
        </aside>
      </div>
    </Shell>
  );
}
