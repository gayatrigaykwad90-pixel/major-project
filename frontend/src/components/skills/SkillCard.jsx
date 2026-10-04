import { humanize } from "../../utils/formatters";

/**
 * A single evidenced skill. Proficiency is the API's 0–100 score.
 */
export default function SkillCard({ skill }) {
  const value = Math.round(skill.proficiency || 0);
  const tone = value >= 75 ? "good" : value >= 45 ? "warn" : "low";
  return (
    <article className="skill-card">
      <div className="skill-card-head">
        <b>{skill.skill_name}</b>
        <span className="skill-value">{value}%</span>
      </div>
      <div className={`meter tone-${tone}`}>
        <i style={{ width: `${Math.min(100, value)}%` }} />
      </div>
      <p className="muted">{humanize(skill.status) || "Skill evidence"}</p>
    </article>
  );
}