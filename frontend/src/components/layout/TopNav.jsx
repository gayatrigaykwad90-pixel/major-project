import { initials } from "../../utils/formatters";

/* Primary destinations. The ids map to the routed sections in App.jsx; the
   labels match the design reference exactly. */
export const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard" },
  { id: "skills", label: "Skills" },
  { id: "careers", label: "Careers" },
  { id: "gap", label: "Skill gaps" },
  { id: "path", label: "Learning path" },
  { id: "coach", label: "AI Coach" },
  { id: "profile", label: "Profile" },
];

export default function TopNav({ active, onNavigate, user, onSignOut, items = NAV_ITEMS }) {
  const roleLabel = user?.role ? String(user.role).replace(/_/g, " ").replace(/\b\w/g, char => char.toUpperCase()) : "Account";

  return (
    <header className="topnav">
      <div className="topnav-inner">
        <a
          className="brand"
          href="#dashboard"
          onClick={event => { event.preventDefault(); onNavigate("dashboard"); }}
        >
          <span className="brand-mark">EG</span>
          <span className="brand-name">EduGraph</span>
        </a>
        <nav className="topnav-links" aria-label="Primary navigation">
          {items.map(item => (
            <button
              key={item.id}
              type="button"
              className="topnav-link"
              aria-current={active === item.id ? "page" : undefined}
              onClick={() => onNavigate(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <div className="topnav-user">
          <span className="avatar" aria-hidden="true">{initials(user?.name)}</span>
          <div className="topnav-user-meta">
            <span className="topnav-user-name">{user?.name || "Account"}</span>
            {user?.role && <span className="topnav-user-role">{roleLabel}</span>}
          </div>
          <button type="button" className="topnav-logout" title="Log out" aria-label="Log out" onClick={onSignOut}><span aria-hidden="true">⏻</span> Log out</button>
        </div>
      </div>
    </header>
  );
}