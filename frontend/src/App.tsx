import { Shell } from "./components/Shell";
import { MemberClaims } from "./pages/MemberClaims";
import { MemberStatus } from "./pages/MemberStatus";
import { MemberUpload } from "./pages/MemberUpload";
import { QualityPage } from "./pages/QualityPage";
import { QueuePage } from "./pages/QueuePage";
import { ReferralPage } from "./pages/ReferralPage";
import { ReviewPage } from "./pages/ReviewPage";
import { Link, usePath } from "./router";

export function App() {
  const [area = "", id, extra] = usePath().split("/").filter(Boolean).map(decodeURIComponent);

  // The key gives each claim a fresh page, so nothing typed for one claim shows up in another.
  if (area === "" || (area === "claims" && !id)) return <QueuePage />;
  if (area === "claims" && id) return <ReviewPage key={id} claimId={id} />;
  if (area === "referrals") return <ReferralPage key={id} claimId={id} />;
  if (area === "quality") return <QualityPage />;
  if (area === "member" && !id) return <MemberClaims />;
  if (area === "member" && id === "new") return <MemberUpload />;
  if (area === "member" && id === "claims" && extra) return <MemberStatus key={extra} claimId={extra} />;
  return (
    <Shell who="assessor" title="Page not found">
      <main className="content">
        <h1>There is no page here</h1>
        <p>
          <Link href="/">Go to my queue</Link>
        </p>
      </main>
    </Shell>
  );
}
