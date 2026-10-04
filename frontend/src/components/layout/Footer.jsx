/* Footer columns match the design reference. Links are wired to real in-app
   destinations where one exists; the remainder are informational placeholders
   shown as plain text so nothing pretends to route somewhere it does not.
   When a signed-in role passes allowLink, links to sections that role cannot
   open also stay static. */
const COLUMNS = [
  {
    title: "Platform",
    links: [
      { label: "Dashboard", to: "dashboard" },
      { label: "Skills", to: "skills" },
      { label: "Careers", to: "careers" },
      { label: "Learning Path", to: "path" },
    ],
  },
  {
    title: "Analysis",
    links: [
      { label: "Skill Gap", to: "gap" },
      { label: "Curriculum Gap", to: "curriculum" },
      { label: "What-If Simulator", to: "whatif" },
      { label: "Recommendations", to: "recommendations" },
    ],
  },
  {
    title: "Account",
    links: [
      { label: "Profile", to: "profile" },
      { label: "Resume Upload", to: "resume" },
      { label: "Log In", to: null },
      { label: "Sign Up", to: null },
    ],
  },
  {
    title: "Company",
    links: [
      { label: "About", to: null },
      { label: "Blog", to: null },
      { label: "Privacy", to: null },
      { label: "Terms", to: null },
    ],
  },
];

export default function Footer({ onNavigate, allowLink }) {
  return (
    <footer className="site-footer">
      <div className="footer-inner">
        <div className="footer-brand">
          <span className="brand-mark">EG</span>
          <span className="brand-name">EduGraph</span>
          <p>Map your evidence to skills, find gaps, and build the career you want.</p>
        </div>
        <div className="footer-columns">
          {COLUMNS.map(column => (
            <div className="footer-column" key={column.title}>
              <h3>{column.title}</h3>
              <ul>
                {column.links.map(link => (
                  <li key={link.label}>
                    {link.to && (!allowLink || allowLink(link.to))
                      ? <button type="button" className="footer-link" onClick={() => onNavigate(link.to)}>{link.label}</button>
                      : <span className="footer-link is-static">{link.label}</span>}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
      <div className="footer-base">
        <span>© 2026 EduGraph. All rights reserved.</span>
        <span>Built for students, by educators.</span>
      </div>
    </footer>
  );
}