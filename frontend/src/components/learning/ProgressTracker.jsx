import { timeAgo } from "../../utils/formatters";

const STATUS_OPTIONS = [
  { value: "not_started", label: "Not started" },
  { value: "in_progress", label: "In progress" },
  { value: "completed", label: "Completed" },
  { value: "paused", label: "Paused" },
];

/**
 * Rows of started resources with an inline status control. The resource title is
 * resolved from the loaded resource list; custom entries fall back to their id.
 */
export default function ProgressTracker({ progress = [], resources = [], onStatusChange }) {
  if (!progress.length) return <p className="empty">Start a recommended resource to track your progress here.</p>;
  return (
    <div className="progress-list">
      {progress.map(item => (
        <div className="progress-row" key={item.id}>
          <div className="progress-row-body">
            <b>{resources.find(resource => resource.id === item.resource_id)?.title || `Resource #${item.resource_id ?? "custom"}`}</b>
            {item.updated_at && <small>Updated {timeAgo(item.updated_at)}</small>}
          </div>
          <span className={`badge tone-${item.status === "completed" ? "good" : item.status === "paused" ? "medium" : "teal"}`}>{STATUS_OPTIONS.find(o => o.value === item.status)?.label || item.status}</span>
          <select aria-label="Progress status" value={item.status} onChange={event => onStatusChange(item.id, event.target.value)}>
            {STATUS_OPTIONS.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select>
        </div>
      ))}
    </div>
  );
}