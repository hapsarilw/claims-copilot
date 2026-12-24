import { useState } from "react";
import type { Page } from "../api/client";
import { AmountPanel } from "../components/AmountPanel";
import { AuditPanel } from "../components/AuditPanel";
import { BillItems } from "../components/BillItems";
import { ChecksPanel } from "../components/ChecksPanel";
import { ClaimHeader } from "../components/ClaimHeader";
import { ClaimPicker } from "../components/ClaimPicker";
import { DecisionPanel } from "../components/DecisionPanel";
import { DocumentPanel } from "../components/DocumentPanel";
import { FieldsPanel } from "../components/FieldsPanel";
import { Icon } from "../components/Icon";
import { MessagesPanel } from "../components/MessagesPanel";
import { Problem } from "../components/Problem";
import { Shell } from "../components/Shell";
import { Link } from "../router";
import { useClaim } from "../useClaim";

export function ReviewPage({ claimId }: { claimId: string }) {
  const { claim, audit, error, busy, confirm, correct, decide, prepare, reopen, dismiss } = useClaim(claimId);
  const [page, setPage] = useState<Page>("receipt");
  const crumbs = (
    <>
      <Link href="/">My queue</Link>
      <Icon name="chevron" size={14} />
      <ClaimPicker claimId={claimId} changed={claim && `${claim.status} ${claim.lane}`} />
    </>
  );

  if (!claim) {
    return (
      <Shell who="assessor" title={claimId} crumbs={crumbs}>
        <main className="content">
          {error ? (
            <Problem text={error} />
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

  const documents = <DocumentPanel documents={claim.documents} page={page} onPage={setPage} />;

  return (
    <Shell who="assessor" title={claim.id} crumbs={crumbs}>
      <main className="content">
        {/* The key replays the animation when a second, different refusal arrives. */}
        {error && <Problem key={error} text={error} onClose={dismiss} />}

        {claim.status === "received" ? (
          <div className="two-columns">
            {documents}
            <section className="card rise unread">
              <h1>{claim.id} has not been read yet</h1>
              <p>A member sent these three photos. The copilot reads them twice, checks them against the policy and then opens the claim for you.</p>
              <button type="button" className="primary big" disabled={busy} onClick={prepare}>
                <Icon name="sparkle" />
                {busy ? "Reading the documents" : "Read the documents with AI"}
              </button>
              <p className="muted small">This uses your Claude API credits, usually less than one cent. It can take a minute.</p>
            </section>
          </div>
        ) : (
          <>
            <ClaimHeader claim={claim} />
            <div className="board">
              {documents}
              <div className="stack">
                <FieldsPanel
                  fields={claim.fields}
                  readBy={claim.read_by}
                  canEdit={claim.status === "open" && !busy}
                  onConfirm={confirm}
                  onPage={setPage}
                />
                <ChecksPanel checks={claim.checks} />
              </div>
              <div className="stack">
                <MessagesPanel messages={claim.messages} />
                <AmountPanel
                  amount={claim.amount}
                  bill={
                    <BillItems
                      items={claim.items}
                      canEdit={claim.status === "open" && !busy}
                      // Open from the start when the items are what needs a look.
                      startOpen={claim.open_doubts.includes("billed_items") || claim.lane_reason.startsWith("the receipt total of")}
                      onCorrect={correct}
                    />
                  }
                />
                <DecisionPanel claim={claim} busy={busy} onDecide={decide} onReopen={reopen} />
              </div>
            </div>
          </>
        )}

        <AuditPanel events={audit} />
      </main>
    </Shell>
  );
}
