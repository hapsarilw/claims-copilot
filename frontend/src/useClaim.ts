import { useCallback, useEffect, useState } from "react";
import { type AuditEvent, type Claim, type Decision, confirmField, correctItem, getAudit, getClaim, prepareClaim, reopenClaim, sendDecision } from "./api/client";

/** Loads one claim and gives the page its two actions. */
export function useClaim(claimId: string) {
  const [claim, setClaim] = useState<Claim>();
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(true);

  // Runs a call, then shows the claim that the server returned. The screen never
  // guesses the new state, so it cannot disagree with the server.
  const run = useCallback(
    async (call: () => Promise<Claim>) => {
      setBusy(true);
      setError(undefined);
      try {
        setClaim(await call());
        setAudit(await getAudit(claimId));
      } catch (problem) {
        setError(problem instanceof Error ? problem.message : "Something went wrong.");
        // Someone else may have changed the claim, so show its latest state.
        await getClaim(claimId).then(setClaim, () => undefined);
        await getAudit(claimId).then(setAudit, () => undefined);
      } finally {
        setBusy(false);
      }
    },
    [claimId],
  );

  useEffect(() => {
    void run(() => getClaim(claimId));
  }, [claimId, run]);

  return {
    claim,
    audit,
    error,
    busy,
    confirm: (name: string, value: string) => run(() => confirmField(claimId, name, value)),
    correct: (number: number, amount: number) => run(() => correctItem(claimId, number, amount)),
    decide: (decision: Decision) => run(() => sendDecision(claimId, decision)),
    prepare: () => run(() => prepareClaim(claimId)),
    reopen: () => run(() => reopenClaim(claimId)),
    dismiss: () => setError(undefined),
  };
}
