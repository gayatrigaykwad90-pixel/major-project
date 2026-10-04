import { priorityTone, priorityOf, barTone } from "../../utils/formatters";

/**
 * One prerequisite-ordered step of the learning path. The index is zero-based
 * from the caller so the visible number stays in sync with ordering.
 */
export default function LearningStep({ step, index }) {
  const current = Math.round((step.proficiency || 0) * 100);
  const target = Math.round((step.target_proficiency || 0) * 100);
  return (
    <li className="path-step">
      <span className="step-index">{String(index + 1).padStart(2, "0")}</span>
      <div className="path-step-body">
        <div className="path-step-head">
          <b>{step.skill_name}</b>
          <span className={`badge tone-${priorityTone(step.bucket)}`}>{priorityOf(step.bucket)}</span>
        </div>
        <div className={`meter tone-${barTone(step.bucket)}`}>
          <i style={{ width: `${Math.min(100, current)}%` }} />
        </div>
        <p className="muted">Current {current}% · target {target}%{step.priority != null ? ` · priority ${step.priority}` : ""}</p>
      </div>
    </li>
  );
}