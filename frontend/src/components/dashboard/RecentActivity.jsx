import { timeAgo } from "../../utils/formatters";

/**
 * Dashboard "Recent Activity" panel. Rows are the student's real progress
 * updates; the empty state replaces the design's sample rows.
 */
export default function RecentActivity({ activity = [] }) {
  return (
    <article className="dashboard-panel recent-activity-panel">
      <div className="panel-header-line">
        <h3>Recent Activity</h3>
      </div>

      {activity.length ? (
        <ul className="activity-bullet-list">
          {activity.map((item) => (
            <li key={item.id} className="activity-bullet-row">
              <span className={`bullet-dot tone-${item.tone || "teal"}`} />
              <div className="activity-bullet-content">
                <span className="activity-title">{item.title}</span>
                <span className="activity-time">{item.time || timeAgo(item.at)}</span>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="empty">Nothing tracked yet. Start a recommended resource to see activity here.</p>
      )}
    </article>
  );
}
