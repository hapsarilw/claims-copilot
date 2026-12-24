import { useState } from "react";
import type { Page } from "./api/client";
import { AmountPanel } from "./components/AmountPanel";
import { AuditPanel } from "./components/AuditPanel";
import { ChecksPanel } from "./components/ChecksPanel";
import { ClaimPicker } from "./components/ClaimPicker";
import { ClaimHeader } from "./components/ClaimHeader";
import { DecisionPanel } from "./components/DecisionPanel";
import { DocumentPanel } from "./components/DocumentPanel";
import { FieldsPanel } from "./components/FieldsPanel";
import { Icon } from "./components/Icon";
import { Shell } from "./components/Shell";
import { useClaim } from "./useClaim";

export function ReviewPage({ claimId, onOpen }: { claimId: string; onOpen: (id: string) => void }) {
  const { claim, audit, error, busy, confirm, decide, dismiss } = useClaim(claimId);
  const [page, setPage] = useState<Page>("receipt");
  const picker = <ClaimPicker claimId={claimId} changed={claim && `${claim.status} ${claim.lane}`} onOpen={onOpen} />;

  if (!claim) {
    return (
      <Shell picker={picker}>
        <main className="content">
          {error ? (
            <div className="banner refused rise" role="alert">
              <Icon name="alert" />
              <span>{error}</span>
            </div>
          ) : (
            <div className="loading" role="status" aria-label="Loading the claim">
              <div className="skeleton hero-skeleton" />
              <div className="board">
                <div className="skeleton tall" />
                <div className="skeleton tall" />
                <div className="skeleton tall" />
              </div>
            </div>
          )}
        </main>
      </Shell>
    );
  }

  return (
    <Shell picker={picker}>
      <main className="content">
        <ClaimHeader claim={claim} />

        {error && (
          // The key replays the animation when a second, different refusal arrives.
          <div key={error} className="banner refused" role="alert">
            <Icon name="alert" />
            <span>{error}</span>
            <button type="button" className="icon-button" aria-label="Close message" onClick={dismiss}>
              <Icon name="x" size={16} />
            </button>
          </div>
        )}

        <div className="board">
          <DocumentPanel documents={claim.documents} page={page} onPage={setPage} />
          <div className="stack">
            <FieldsPanel fields={claim.fields} readBy={claim.read_by} canEdit={claim.status === "open" && !busy} onConfirm={confirm} onPage={setPage} />
            <ChecksPanel checks={claim.checks} />
          </div>
          <div className="stack">
            <AmountPanel amount={claim.amount} items={claim.items} />
            <DecisionPanel claim={claim} busy={busy} onDecide={decide} />
          </div>
        </div>

        <AuditPanel events={audit} />
      </main>
    </Shell>
  );
}
