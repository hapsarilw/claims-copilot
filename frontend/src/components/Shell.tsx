import type { ReactNode } from "react";

/** The bar at the top of every page. `band` is the page's own heading, in the same colour. */
export function Shell({ band, children }: { band: ReactNode; children: ReactNode }) {
  return (
    <>
      <header className="masthead">
        <div className="topbar">
          <strong>Claims copilot</strong>
          <span>Bima Prakoso, assessor</span>
        </div>
        {band}
      </header>
      <main className="content">{children}</main>
    </>
  );
}
