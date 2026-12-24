import { type ChangeEvent, useEffect, useRef, useState } from "react";
import { type Page, sendClaim } from "../api/client";
import { Icon } from "../components/Icon";
import { MemberShell } from "../components/MemberShell";
import { PhotoViewer } from "../components/PhotoViewer";
import { Problem } from "../components/Problem";
import { PAGE_TITLES } from "../format";
import { type Photo, takePhoto } from "../photo";
import { go } from "../router";

const PAGES = Object.keys(PAGE_TITLES) as Page[];
const HELP: Record<Page, string> = {
  receipt: "Shows what you paid",
  invoice: "Lists each item and its price",
  summary: "Signed by your doctor",
};

export function MemberUpload() {
  const [photos, setPhotos] = useState<Partial<Record<Page, Photo>>>({});
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const missing = PAGES.filter((page) => !photos[page]);
  const doubtful = PAGES.filter((page) => photos[page]?.problem);

  // Free the previews when the page closes.
  const latest = useRef(photos);
  latest.current = photos;
  useEffect(() => () => Object.values(latest.current).forEach((photo) => URL.revokeObjectURL(photo.preview)), []);

  async function add(page: Page, file: Blob) {
    setError(undefined);
    try {
      const photo = await takePhoto(file);
      if (photos[page]) URL.revokeObjectURL(photos[page].preview);
      setPhotos((now) => ({ ...now, [page]: photo }));
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "We can't open this file.");
    }
  }

  async function useSamples() {
    for (const page of PAGES) {
      const answer = await fetch(`/api/claims/CLM-24817/documents/${page}`);
      if (answer.ok) await add(page, await answer.blob());
    }
  }

  async function send() {
    const { receipt, invoice, summary } = photos;
    if (!receipt || !invoice || !summary) return;
    setBusy(true);
    try {
      const claim = await sendClaim({ receipt: receipt.file, invoice: invoice.file, summary: summary.file });
      go(`/member/claims/${claim.id}`);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
    <MemberShell title="Add your documents" back={{ href: "/member", label: "Back to my claims" }}>
      <div>
        <h1>Add your documents</h1>
        <p className="muted">We check each photo while you still have the papers.</p>
      </div>
      {error && <Problem text={error} />}

      <ul className="photos">
        {PAGES.map((page) => (
          <Slot key={page} page={page} photo={photos[page]} onPhoto={add} />
        ))}
      </ul>

      <div className="member-end">
        <p className="muted">
          {missing.length > 0
            ? `Still needed: ${missing.map((page) => PAGE_TITLES[page].toLowerCase()).join(", ")}.`
            : doubtful.length > 0
              ? "You can send it as it is. We may contact you if we can't read something."
              : "All three photos are sharp and bright."}
        </p>
        <button type="button" className={doubtful.length ? "big" : "primary big"} disabled={busy || missing.length > 0} onClick={send}>
          {busy ? "Sending" : doubtful.length && !missing.length ? "Send claim anyway" : "Send claim"}
        </button>
        {missing.length === PAGES.length && (
          <button type="button" className="link" onClick={useSamples}>
            No photos at hand? Use the demo's sample papers
          </button>
        )}
      </div>
    </MemberShell>
  );
}

function Slot({ page, photo, onPhoto }: { page: Page; photo?: Photo; onPhoto: (page: Page, file: Blob) => void }) {
  const [viewing, setViewing] = useState(false);
  const title = `Your ${PAGE_TITLES[page].toLowerCase()}`;

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // so choosing the same file again still counts
    if (file) onPhoto(page, file);
  }

  return (
    <li className={photo?.problem ? "photo doubtful" : "photo"}>
      {photo ? (
        <button type="button" className="photo-open" aria-label={`${title}, view it larger`} onClick={() => setViewing(true)}>
          <img src={photo.preview} alt="" />
          <span className="photo-zoom">
            <Icon name="zoomIn" size={13} />
          </span>
        </button>
      ) : (
        <span className="photo-empty">
          <Icon name="camera" />
        </span>
      )}
      {photo && viewing && <PhotoViewer title={title} src={photo.preview} onClose={() => setViewing(false)} />}
      <span className="photo-text" role="status">
        <strong>{PAGE_TITLES[page]}</strong>
        <span>{photo ? (photo.problem ?? "Sharp and bright") : HELP[page]}</span>
      </span>
      <label className={photo?.problem ? "button primary-link" : "button"}>
        {photo ? (photo.problem ? "Take photo again" : "Change") : "Add photo"}
        <span className="hidden"> of the {PAGE_TITLES[page].toLowerCase()}</span>
        <input type="file" accept="image/jpeg,image/png" className="hidden" onChange={choose} />
      </label>
    </li>
  );
}
