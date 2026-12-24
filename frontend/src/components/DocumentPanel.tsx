import { type MouseEvent, useLayoutEffect, useRef, useState } from "react";
import type { Claim, Page } from "../api/client";
import { Icon } from "./Icon";

type Props = { documents: Claim["documents"]; page: Page; onPage: (page: Page) => void };

// Where zoom lands when nobody pointed at a spot: the values are on the right, near the top.
const START = { x: 1, y: 0.3 };

export function DocumentPanel({ documents, page, onPage }: Props) {
  const [zoomed, setZoomed] = useState(false);
  const target = useRef(START);
  const paper = useRef<HTMLDivElement>(null);
  const shown = documents.find((document) => document.page === page);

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
  const name = shown.title.toLowerCase();

  return (
    <section className="viewer" id="documents" aria-label="Documents">
      <div className="viewer-bar">
        <div className="tabs">
          {documents.map((document) => (
            <button key={document.page} type="button" aria-pressed={document.page === page} onClick={() => onPage(document.page)}>
              {document.title}
            </button>
          ))}
        </div>
        <div className="viewer-tools">
          <button type="button" onClick={() => toggle()}>
            <Icon name={zoomed ? "zoomOut" : "zoomIn"} />
            {zoomed ? "Fit" : "Zoom in"}
          </button>
          <a href={`/api${shown.url}`} target="_blank" rel="noreferrer" aria-label={`Open the ${name} in a new tab`}>
            <Icon name="external" />
          </a>
        </div>
      </div>

      {/* The box scrolls, so it takes keyboard focus. Clicking the picture is a shortcut for the zoom button. */}
      <div ref={paper} className={zoomed ? "paper zoomed" : "paper"} role="region" aria-label={shown.title} tabIndex={0}>
        <img src={`/api${shown.url}`} alt={`The ${name} the member sent`} onClick={zoomHere} />
      </div>
    </section>
  );
}
