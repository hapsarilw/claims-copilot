import { type MemberClaim, myClaims } from "../api/client";
import { MemberShell } from "../components/MemberShell";
import { Problem } from "../components/Problem";
import { rupiah, weekday } from "../format";
import { Link } from "../router";
import { useLoad } from "../useLoad";

export const SAYS: Record<MemberClaim["status"], string> = {
  received: "Received",
  checking: "Being checked",
  needs_reply: "We need an answer from you",
  approved: "Approved",
  rejected: "Not approved",
};

export function MemberClaims() {
  const { data: claims, error, reload } = useLoad(myClaims, []);
  return (
    <MemberShell title="Your claims">
      <h1>Your claims</h1>
      {error && <Problem text={error} onRetry={reload} />}
      <ul className="member-list">
        {claims?.map((claim) => (
          <li key={claim.id}>
            <Link href={`/member/claims/${claim.id}`}>
              <span>
                <strong>{claim.provider ?? "New claim"}</strong>
                <small>Sent {weekday(claim.received_at)}</small>
              </span>
              <span className={claim.status === "needs_reply" ? "needs" : undefined}>
                {claim.status === "approved" ? `Approved, ${rupiah(claim.payable)}` : SAYS[claim.status]}
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <Link href="/member/new" className="button primary-link">
        Send a new claim
      </Link>
    </MemberShell>
  );
}
