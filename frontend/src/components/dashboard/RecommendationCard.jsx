/**
 * A single recommended learning resource. Relevance is the API-provided match
 * score; when absent we simply omit the chip rather than guessing.
 */
export default function RecommendationCard({ resource, onStart }) {
  return (
    <article className="recommendation-card">
      <div className="recommendation-body">
        <h3>{resource.title}</h3>
        <p className="muted">
          {resource.resource_type || "Learning resource"}
          {resource.skill_ids?.length ? ` · covers ${resource.skill_ids.length} required skill${resource.skill_ids.length > 1 ? "s" : ""}` : ""}
        </p>
        {resource.description && <p>{resource.description}</p>}
      </div>
      <div className="recommendation-actions">
        {resource.relevance != null && <span className="badge tone-medium">{Math.round(resource.relevance * 100)}% match</span>}
        {onStart && <button type="button" className="secondary" onClick={() => onStart(resource.id)}>Track progress</button>}
        {resource.url && <a href={resource.url} target="_blank" rel="noreferrer">Open ↗</a>}
      </div>
    </article>
  );
}