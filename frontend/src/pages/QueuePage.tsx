import { useState } from "react";
import { type ClaimRow, listClaims } from "../api/client";
import { Problem } from "../components/Problem";
import { Shell } from "../components/Shell";
import { waited } from "../format";
import { Link } from "../router";
import { useLoad } from "../useLoad";

const toDecide = (row: ClaimRow) => row.status === "open" || row.status === "received";
const inLane = (lane: ClaimRow["lane"]) => (row: ClaimRow) => row.status === "open" && row.lane === lane;

// `always` filters stay visible at zero. The others appear when there is something in them.
const FILTERS: { name: string; keep: (row: ClaimRow) => boolean; always?: boolean }[] = [
  { name: "All", keep: toDecide, always: true },
  { name: "Ready", keep: inLane("Ready"), always: true },
  { name: "Check", keep: inLane("Check"), always: true },
  { name: "Refer", keep: inLane("Refer"), always: true },
  { name: "Questioned", keep: (row) => row.questioned },
  { name: "Waiting for others", keep: (row) => row.status === "waiting_for_member" || row.status === "referred" },
  { name: "Decided", keep: (row) => row.status === "approved" || row.status === "rejected" },
];

const WHERE: Partial<Record<ClaimRow["status"], [label: string, why: string]>> = {
  received: ["New", "The documents have not been read yet"],
  waiting_for_member: ["Asked", "Waiting for the member to answer"],
  referred: ["Referred", "With the medical adviser"],
  approved: ["Approved", "Decided"],
  rejected: ["Rejected", "Decided"],
};

const FIRST = 8;

export function QueuePage() {
  const { data: rows, error, reload } = useLoad(listClaims, []);
  const [filter, setFilter] = useState("All");
  const [find, setFind] = useState("");
  const [all, setAll] = useState(false);

  const wanted = find.trim().toLowerCase();
  const chosen = FILTERS.find(({ name }) => name === filter)!;
  // A search looks through every claim, so nothing seems lost because of the filter.
  const matching = (rows ?? []).filter(wanted ? (row) => `${row.id} ${row.member}`.toLowerCase().includes(wanted) : chosen.keep);
  const shown = all || wanted ? matching : matching.slice(0, FIRST);
  const count = (rows ?? []).filter(toDecide).length;

  return (
    <Shell who="assessor" title="My queue">
      <main className="content">
        <div className="page-head">
          <div>
            <h1>{rows ? `${count} ${count === 1 ? "claim" : "claims"} to decide` : "My queue"}</h1>
            <p className="muted">Longest wait first. The lane shows how much attention a claim needs.</p>
          </div>
          <label className="find">
            Find a claim or member
            <input type="search" value={find} onChange={(event) => setFind(event.target.value)} />
          </label>
        </div>

        {error && <Problem text={error} onRetry={reload} />}

        {rows && (
          <>
            <div className="filters" role="group" aria-label="Show">
              {FILTERS.map(({ name, keep, always }) => {
                const inside = rows.filter(keep).length;
                if (!inside && !always) return null;
                return (
                  <button
                    key={name}
                    type="button"
                    className={!wanted && filter === name ? "primary" : undefined}
                    aria-pressed={!wanted && filter === name}
                    onClick={() => {
                      setFilter(name);
                      setFind("");
                      setAll(false);
                    }}
                  >
                    {name} {inside}
                  </button>
                );
              })}
            </div>

            <div className="card table-card">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Claim</th>
                    <th scope="col">Member</th>
                    <th scope="col">Lane</th>
                    <th scope="col">Why</th>
                    <th scope="col" className="number">
                      Payable, Rp
                    </th>
                    <th scope="col" className="number">
                      Received
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map((row) => (
                    <Row key={row.id} row={row} />
                  ))}
                </tbody>
              </table>
              {shown.length === 0 && (
                <p className="nothing">{wanted ? `No claim or member matches “${find.trim()}”.` : "No claims here right now."}</p>
              )}
            </div>

            {matching.length > shown.length && (
              <button type="button" className="more" onClick={() => setAll(true)}>
                Show {matching.length - shown.length} more
              </button>
            )}
          </>
        )}
      </main>
    </Shell>
  );
}

function Row({ row }: { row: ClaimRow }) {
  const [label, why] = WHERE[row.status] ?? [row.lane, row.lane_reason];
  return (
    <tr>
      <th scope="row">
        <Link href={`/claims/${row.id}`}>{row.id}</Link>
      </th>
      <td>{row.member}</td>
      <td>
        <span className={`lane-tag tag-${label.toLowerCase()}`}>{label}</span>
      </td>
      <td>{row.questioned ? "The member questions the decision" : why.charAt(0).toUpperCase() + why.slice(1)}</td>
      <td className="number">{row.status === "received" ? "" : row.payable.toLocaleString("en-US")}</td>
      <td className="number">{waited(row.received_at)} ago</td>
    </tr>
  );
}
