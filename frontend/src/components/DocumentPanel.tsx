import type { CSSProperties } from "react";
import type { Claim, Page } from "../api/client";
import { useZoom } from "../useZoom";
import { Icon } from "./Icon";

type Props = { documents: Claim["documents"]; page: Page; onPage: (page: Page) => void };

export function DocumentPanel({ documents, page, onPage }: Props) {
  const { zoomed, box, toggle, zoomHere } = useZoom(page);
  const index = Math.max(0, documents.findIndex((document) => document.page === page));
  const shown = documents[index];
  // The two numbers place the sliding highlight under the chosen tab.
  const slider = { "--count": documents.length, "--index": index } as CSSProperties;

  if (!shown) return null;

  return (
    <section className="card rise documents">
      <div className="card-head">
        <h2>
          <Icon name="file" />
          Documents
        </h2>
        <div className="document-tools">
          <button type="button" onClick={toggle}>
            <Icon name={zoomed ? "zoomOut" : "zoomIn"} size={16} />
            {zoomed ? "Fit" : "Zoom in"}
          </button>
          <a href={`/api${shown.url}`} target="_blank" rel="noreferrer" aria-label={`Open the ${shown.title.toLowerCase()} in a new tab`}>
            <Icon name="external" size={16} />
          </a>
        </div>
      </div>

      <div className="segmented" style={slider}>
        <span className="segmented-thumb" aria-hidden="true" />
        {documents.map((document) => (
          <button key={document.page} type="button" aria-pressed={document.page === page} onClick={() => onPage(document.page)}>
            {document.title}
          </button>
        ))}
      </div>

      {/* The box scrolls, so it takes keyboard focus. Clicking the picture is a shortcut for the zoom button. */}
      <div ref={box} className={zoomed ? "paper zoomed" : "paper"} role="region" aria-label={shown.title} tabIndex={0}>
        {/* A new key on each page makes the picture fade in again. */}
        <img key={shown.page} src={`/api${shown.url}`} alt={`The ${shown.title.toLowerCase()} the member sent`} onClick={zoomHere} />
      </div>
    </section>
  );
}
