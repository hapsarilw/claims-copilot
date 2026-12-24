import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

// Only the review screen exists. The test page arrives in week 5 of the plan.
const NAV: { label: string; icon: IconName; current?: boolean; soon?: string }[] = [
  { label: "Claim review", icon: "inbox", current: true },
  { label: "Test page", icon: "flask", soon: "Week 5" },
];

export function Shell({ crumb, children }: { crumb: string; children: ReactNode }) {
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
            {NAV.map((item) => (
              <li key={item.label}>
                <span className={item.current ? "nav-item current" : "nav-item"} aria-current={item.current ? "page" : undefined}>
                  <Icon name={item.icon} />
                  {item.label}
                  {item.soon && <em className="soon">{item.soon}</em>}
                </span>
              </li>
            ))}
          </ul>
        </nav>

        <div className="me">
          <span className="avatar">BP</span>
          <span>
            <strong>Bima Prakoso</strong>
            <small>Assessor</small>
          </span>
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <p className="crumbs">
            <span>Claims</span>
            <Icon name="chevron" size={14} />
            <strong>{crumb}</strong>
          </p>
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
