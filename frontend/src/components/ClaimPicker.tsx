import { useEffect, useState } from "react";
import { type ClaimRow, listClaims } from "../api/client";

const DECIDED: Record<Exclude<ClaimRow["status"], "open">, string> = {
  approved: "approved",
  waiting_for_member: "waiting for member",
  referred: "referred",
  rejected: "rejected",
};

/** `changed` is any value that changes when the open claim does, so the list stays up to date. */
export function ClaimPicker({ claimId, changed, onOpen }: { claimId: string; changed?: string; onOpen: (id: string) => void }) {
  const [rows, setRows] = useState<ClaimRow[]>([]);

  useEffect(() => {
    // Without the list the open claim still works, and the page itself reports a server that is down.
    listClaims().then(setRows, () => undefined);
  }, [changed]);

  const open = rows.filter((row) => row.status === "open");
  const decided = rows.filter((row) => row.status !== "open");

  return (
    <select className="picker" aria-label="Open a claim" value={claimId} onChange={(event) => onOpen(event.target.value)}>
      {!rows.some((row) => row.id === claimId) && <option value={claimId}>{claimId}</option>}
      {open.length > 0 && (
        <optgroup label="To decide">
          {open.map((row) => (
            <option key={row.id} value={row.id}>
              {row.id}, {row.member} ({row.lane})
            </option>
          ))}
        </optgroup>
      )}
      {decided.length > 0 && (
        <optgroup label="Decided">
          {decided.map((row) => (
            <option key={row.id} value={row.id}>
              {row.id}, {row.member} ({row.status !== "open" && DECIDED[row.status]})
            </option>
          ))}
        </optgroup>
      )}
    </select>
  );
}
