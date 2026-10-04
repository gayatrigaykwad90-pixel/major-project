import { priorityOf, priorityTone, barTone } from "../../utils/formatters";

/**
 * Requirement-by-requirement breakdown for a single career. Rendered as a
 * modal body when the student opens "View requirements" from the browser.
 */
export default function CareerRequirements({ career, items = [], loading, error, onClose }) {
  return (
    <div className="career-requirements">
      <p className="muted">
        What <b>{career?.name || "this role"}</b> expects, measured against your evidence.
        Missing means no evidence yet; weak means evidence sits below the expected level.
      </p>
      {loading && <p className="muted" role="status">Analysing your gaps…</p>}
      {error && <p className="error">{error}</p>}
      {!loading && !items.length && <p className="empty">No requirement data for this role yet.</p>}
      {items.length > 0 && (
        <ul className="requirement-list">
          {items.map(item => (
            <li className="requirement-row" key={item.skill_id}>
              <div className="requirement-head">
                <b>{item.skill_name}</b>
                <span className={`badge tone-${priorityTone(item.bucket)}`}>{priorityOf(item.bucket)}</span>
              </div>
              <div className={`meter tone-${barTone(item.bucket)}`}>
                <i style={{ width: `${Math.min(100, Math.round((item.proficiency || 0) * 100))}%` }} />
              </div>
              <div className="requirement-values">
                <span>Current {Math.round((item.proficiency || 0) * 100)}%</span>
                <span>Target {Math.round((item.target_proficiency || 0) * 100)}%</span>
              </div>
            </li>
          ))}
        </ul>
      )}
      {onClose && <div className="form-actions"><button type="button" className="secondary" onClick={onClose}>Close</button></div>}
    </div>
  );
}