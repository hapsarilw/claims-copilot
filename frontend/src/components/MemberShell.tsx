import { type ReactNode, useEffect } from "react";
import { Link } from "../router";

/** The member's pages are made for a phone. On a wide screen they stay one narrow column. */
export function MemberShell({ title, back, children }: { title: string; back?: { href: string; label: string }; children: ReactNode }) {
  useEffect(() => {
    document.title = `${title}, Care`;
  }, [title]);

  return (
    <div className="member">
      <main>
        {back && (
          <Link href={back.href} className="member-back">
            {back.label}
          </Link>
        )}
        {children}
      </main>
      <footer>
        Demo of Ratna Wibowo's phone. <Link href="/">Back to the staff screens</Link>
      </footer>
    </div>
  );
}
