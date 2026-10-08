import { initials } from "../../utils/formatters";

/* Primary destinations. The ids map to the routed sections in App.jsx; the
   labels match the design reference exactly. */
export const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard" },
  { id: "skills", label: "Skills" },
  { id: "careers", label: "Careers" },
  { id: "gap", label: "Skill Gap" },
  { id: "path", label: "Learning Path" },
  { id: "coach", label: "AI Coach" },
];

export default function TopNav({ active, onNavigate, user, onSignOut, items = NAV_ITEMS }) {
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
          <span className="topnav-user-name">{user?.name || "Account"}</span>
          <button type="button" className="icon-button" title="Sign out" aria-label="Sign out" onClick={onSignOut}>⏻</button>
        </div>
      </div>
    </header>
  );
}