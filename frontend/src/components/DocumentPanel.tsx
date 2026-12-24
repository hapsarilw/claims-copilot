import type { CSSProperties } from "react";
import type { Claim, Page } from "../api/client";
import { Icon } from "./Icon";

type Props = { documents: Claim["documents"]; page: Page; onPage: (page: Page) => void };

export function DocumentPanel({ documents, page, onPage }: Props) {
  const index = Math.max(0, documents.findIndex((document) => document.page === page));
  const shown = documents[index];
  // The two numbers place the sliding highlight under the chosen tab.
  const slider = { "--count": documents.length, "--index": index } as CSSProperties;

  return (
    <section className="card rise documents">
      <div className="card-head">
        <h2>
          <Icon name="file" />
          Documents
        </h2>
        <span className="count">{documents.length}</span>
      </div>

      <div className="segmented" style={slider}>
        <span className="segmented-thumb" aria-hidden="true" />
        {documents.map((document) => (
          <button key={document.page} type="button" aria-pressed={document.page === page} onClick={() => onPage(document.page)}>
            {document.title}
          </button>
        ))}
      </div>

      {shown && (
        <a className="paper" href={`/api${shown.url}`} target="_blank" rel="noreferrer">
          {/* A new key on each page makes the picture fade in again. */}
          <img key={shown.page} src={`/api${shown.url}`} alt={`${shown.title}, open full size`} />
          <span className="paper-hint">
            <Icon name="external" size={14} />
            Open full size
          </span>
        </a>
      )}
    </section>
  );
}
