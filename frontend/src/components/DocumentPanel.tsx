import type { Claim, Page } from "../api/client";

type Props = { documents: Claim["documents"]; page: Page; onPage: (page: Page) => void };

export function DocumentPanel({ documents, page, onPage }: Props) {
  const shown = documents.find((document) => document.page === page);
  return (
    <section className="panel">
      <h2>Documents</h2>
      <div className="tabs">
        {documents.map((document) => (
          <button key={document.page} type="button" aria-pressed={document.page === page} onClick={() => onPage(document.page)}>
            {document.title}
          </button>
        ))}
      </div>
      {shown && (
        <a className="paper" href={`/api${shown.url}`} target="_blank" rel="noreferrer">
          <img src={`/api${shown.url}`} alt={`${shown.title}, open full size`} />
        </a>
      )}
    </section>
  );
}
