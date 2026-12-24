import { type CSSProperties, type MouseEvent, useLayoutEffect, useRef, useState } from "react";
import type { Claim, Page } from "../api/client";
import { Icon } from "./Icon";

type Props = { documents: Claim["documents"]; page: Page; onPage: (page: Page) => void };

// Where zoom lands when nobody pointed at a spot: the values are on the right, near the top.
const START = { x: 1, y: 0.3 };

export function DocumentPanel({ documents, page, onPage }: Props) {
  const [zoomed, setZoomed] = useState(false);
  const target = useRef(START);
  const paper = useRef<HTMLDivElement>(null);
  const index = Math.max(0, documents.findIndex((document) => document.page === page));
  const shown = documents[index];
  // The two numbers place the sliding highlight under the chosen tab.
  const slider = { "--count": documents.length, "--index": index } as CSSProperties;

  useLayoutEffect(() => {
    const box = paper.current;
    if (!box) return;
    const { x, y } = target.current;
    box.scrollTo(
      zoomed ? { left: box.scrollWidth * x - box.clientWidth / 2, top: box.scrollHeight * y - box.clientHeight / 2 } : { left: 0, top: 0 },
    );
  }, [zoomed, page]);

  function toggle(spot = START) {
    target.current = spot;
    setZoomed(!zoomed);
  }

  function zoomHere(event: MouseEvent<HTMLImageElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    toggle({ x: (event.clientX - box.left) / box.width, y: (event.clientY - box.top) / box.height });
  }

  if (!shown) return null;

  return (
    <section className="card rise documents">
      <div className="card-head">
        <h2>
          <Icon name="file" />
          Documents
        </h2>
        <div className="document-tools">
          <button type="button" onClick={() => toggle()}>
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
      <div ref={paper} className={zoomed ? "paper zoomed" : "paper"} role="region" aria-label={shown.title} tabIndex={0}>
        {/* A new key on each page makes the picture fade in again. */}
        <img key={shown.page} src={`/api${shown.url}`} alt={`The ${shown.title.toLowerCase()} the member sent`} onClick={zoomHere} />
      </div>
    </section>
  );
}
