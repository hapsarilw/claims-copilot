import { type ReactNode, useEffect } from "react";
import { Link, usePath } from "../router";
import { Icon, type IconName } from "./Icon";

// There is no login yet, so each page belongs to one invented person.
const PEOPLE = {
  assessor: { name: "Bima Prakoso", role: "Assessor", initials: "BP" },
  adviser: { name: "Dr. Lina Hartono", role: "Medical adviser", initials: "LH" },
  lead: { name: "Maria Tanod", role: "Team lead", initials: "MT" },
};

const NAV: { label: string; icon: IconName; href: string; also?: string }[] = [
  { label: "My queue", icon: "inbox", href: "/", also: "/claims" },
  { label: "Referrals", icon: "share", href: "/referrals" },
  { label: "Quality", icon: "chart", href: "/quality" },
];

type Props = { who: keyof typeof PEOPLE; title: string; crumbs?: ReactNode; children: ReactNode };

export function Shell({ who, title, crumbs, children }: Props) {
  const path = usePath();
  const person = PEOPLE[who];

  useEffect(() => {
    document.title = `${title}, Claims copilot`;
  }, [title]);

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">
            <Icon name="shield" size={20} />
          </span>
          <span>
            <strong>Claims copilot</strong>
            <small>Health claims review</small>
          </span>
        </div>

        <nav aria-label="Main">
          <p className="nav-heading">Workspace</p>
          <ul>
            {NAV.map(({ label, icon, href, also }) => {
              const current = path === href || (href !== "/" && path.startsWith(href)) || (also !== undefined && path.startsWith(also));
              return (
                <li key={href}>
                  <Link href={href} className={current ? "nav-item current" : "nav-item"} aria-current={current ? "page" : undefined}>
                    <Icon name={icon} />
                    {label}
                  </Link>
                </li>
              );
            })}
            <li>
              <span className="nav-item later">
                <Icon name="flask" />
                Test page
                <em className="soon">Week 5</em>
              </span>
            </li>
          </ul>
          <p className="nav-heading">Member</p>
          <ul>
            <li>
              <Link href="/member" className="nav-item">
                <Icon name="phone" />
                Ratna's claims
              </Link>
            </li>
          </ul>
        </nav>

        <div className="me">
          <span className="avatar">{person.initials}</span>
          <span>
            <strong>{person.name}</strong>
            <small>{person.role}</small>
          </span>
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div className="crumbs">{crumbs ?? <strong>{title}</strong>}</div>
          <span className="pill demo">
            <Icon name="sparkle" size={14} />
            Demo data, all invented
          </span>
        </header>
        {children}
      </div>
    </div>
  );
}
