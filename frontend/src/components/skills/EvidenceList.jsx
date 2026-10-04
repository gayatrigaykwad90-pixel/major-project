import { humanize } from "../../utils/formatters";

/**
 * Evidence table for the student's skills. Kept separate from the graph so the
 * same data can be read as text or explored visually.
 */
export default function EvidenceList({ items = [], onAddEvidence }) {
  if (!items.length) {
    return (
      <div className="empty-block">
        <p className="empty">No skill evidence yet.</p>
        {onAddEvidence && <button type="button" className="primary" onClick={onAddEvidence}>Add resume evidence</button>}
      </div>
    );
  }
  return (
    <div className="evidence-list">
      {items.map(item => {
        const value = Math.round(item.proficiency || 0);
        return (
          <div className="evidence-row" key={item.skill_id}>
            <div className="evidence-row-body">
              <b>{item.skill_name}</b>
              <small>{humanize(item.status) || "Skill evidence"}</small>
            </div>
            <div className="meter">
              <i style={{ width: `${Math.min(100, value)}%` }} />
            </div>
            <span className="evidence-value">{value}%</span>
          </div>
        );
      })}
    </div>
  );
}