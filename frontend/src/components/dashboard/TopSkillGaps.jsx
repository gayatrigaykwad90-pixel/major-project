import { priorityOf, priorityTone } from "../../utils/formatters";

/**
 * Dashboard "Top Skill Gaps" panel: the three highest-priority open gaps for the
 * target role. Rows come from the real gap analysis — never sample data.
 */
export default function TopSkillGaps({ gaps = [], careerName, readinessStatus, onFullAnalysis, onAction }) {
  const items = gaps.slice(0, 3).map((g) => ({
    id: g.skill_id,
    skill_name: g.skill_name,
    priority: priorityOf(g.bucket),
    tone: priorityTone(g.bucket),
    subtitle: g.reason || `Target ${Math.round((g.target_proficiency || 0) * 100)}% · Current ${Math.round((g.proficiency || 0) * 100)}%`,
    actionLabel: g.bucket === "missing" ? "Find courses →" : "View requirements →",
  }));

  return (
    <article className="dashboard-panel top-skill-gaps-panel">
      <div className="panel-header-line">
        <h3>Top Skill Gaps</h3>
        {onFullAnalysis && (
          <button type="button" className="link-button" onClick={onFullAnalysis}>
            Full analysis →
          </button>
        )}
      </div>

      {items.length ? (
        <div className="top-gaps-list">
          {items.map((gap) => (
            <div key={gap.id} className="top-gap-row">
              <div className="top-gap-left">
                <div className="top-gap-title-line">
                  <span className={`bullet-dot tone-${gap.tone}`} />
                  <strong className="top-gap-name">{gap.skill_name}</strong>
                  <span className={`badge tone-${gap.tone}`}>{gap.priority}</span>
                </div>
                <p className="top-gap-subtitle">{gap.subtitle}</p>
              </div>
              <button
                type="button"
                className="link-button top-gap-action"
                onClick={() => onAction && onAction(gap)}
              >
                {gap.actionLabel}
              </button>
            </div>
          ))}
        </div>
      ) : (
        <p className="empty">
          {!careerName
            ? "Choose a career target to see your skill priorities."
            : readinessStatus === "not_enough_evidence"
              ? `Add supporting evidence to measure skill gaps for ${careerName}.`
              : readinessStatus
                ? `No open gaps were found for ${careerName} using your current evidence.`
                : "Skill-gap analysis is unavailable until your readiness data loads."}
        </p>
      )}
    </article>
  );
}
