import { priorityOf, priorityTone, isMet } from "../../utils/formatters";

/**
 * One row per top gap (design: dot + skill name + priority badge + action).
 * Priority label and tone both come from the gap bucket so they never drift.
 */
export default function SkillGapCard({ gap, actionLabel = "See resources →", onAction }) {
  const tone = priorityTone(gap.bucket);
  return (
    <article className="gap-card">
      <span className={`gap-dot tone-${tone}`} aria-hidden="true" />
      <div className="gap-card-body">
        <div className="gap-card-head">
          <h3>{gap.skill_name}</h3>
          <span className={`badge tone-${tone}`}>
  {isMet(gap.proficiency, gap.target_proficiency) ? "Met" : gap.bucket === "strong" ? "Near target" : priorityOf(gap.bucket)}
</span>
        </div>
        <p>{gap.reason || `Required at ${Math.round((gap.target_proficiency || 0) * 100)}% — you are at ${Math.round((gap.proficiency || 0) * 100)}%.`}</p>
      </div>
      <button type="button" className="link-button" onClick={onAction}>{actionLabel}</button>
    </article>
  );
}