/**
 * Dashboard "Skill Areas" card. Proficiency is the API's 0–100 score; areas are
 * the strongest evidenced skills. When nothing is evidenced yet the card says
 * so rather than inventing sample rows.
 */
export default function SkillAreasCard({ skills = [], onViewAll }) {
  const items = skills.slice(0, 6).map(skill => {
    const pct = Math.round(Number(skill.proficiency || 0));
    const tone = pct >= 60 ? "good" : pct >= 35 ? "warn" : "low";
    return { name: skill.skill_name || skill.name, pct, tone };
  });

  return (
    <article className="skill-areas-card">
      <div className="skill-areas-head">
        <h3>Skill Areas</h3>
        {onViewAll && (
          <button type="button" className="link-button" onClick={onViewAll}>
            View all
          </button>
        )}
      </div>

      {items.length ? (
        <div className="skill-areas-grid">
          {items.map((item) => (
            <div key={item.name} className="skill-area-row">
              <div className="skill-area-meta">
                <span className="skill-area-name">{item.name}</span>
                <span className="skill-area-pct">{item.pct}%</span>
              </div>
              <div className={`meter tone-${item.tone}`}>
                <i style={{ width: `${Math.min(100, Math.max(0, item.pct))}%` }} />
              </div>
            </div>
          ))}
        </div>
      ) : (
        <p className="empty">No evidenced skills yet. Upload a résumé or add evidence to see your skill areas.</p>
      )}
    </article>
  );
}
