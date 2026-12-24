import { useEffect, useState } from "react";
import { ReviewPage } from "./ReviewPage";

const FIRST = "CLM-24817";
const fromAddress = () => new URLSearchParams(location.search).get("claim") ?? FIRST;

/** Keeps the open claim in the address, so refresh, bookmarks and the back button work. */
export function App() {
  const [claimId, setClaimId] = useState(fromAddress);

  useEffect(() => {
    const back = () => setClaimId(fromAddress());
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, []);

  function open(id: string) {
    history.pushState(null, "", `?claim=${encodeURIComponent(id)}`);
    setClaimId(id);
  }

  // The key gives each claim a fresh page, so nothing typed for one claim shows up in another.
  return <ReviewPage key={claimId} claimId={claimId} onOpen={open} />;
}
