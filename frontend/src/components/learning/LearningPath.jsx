import LearningStep from "./LearningStep";

/**
 * The ordered, prerequisite-aware plan. Steps arrive already ordered by the
 * backend learning-path service, so we render them top-to-bottom untouched.
 */
export default function LearningPath({ steps = [], loading, onRefresh }) {
  return (
    <section className="panel learning-path">
      <div className="panel-heading">
        <div>
          <h2>Prerequisite-aware learning plan</h2>
          <p className="section-intro">Ordered so each skill&apos;s prerequisites come first — work from the top down.</p>
        </div>
        {onRefresh && <button type="button" className="secondary" onClick={onRefresh}>Refresh plan</button>}
      </div>
      {loading && <p className="muted" role="status">Building your path…</p>}
      {!loading && !steps.length && <p className="empty">Set a career target to generate an ordered plan.</p>}
      {steps.length > 0 && (
        <ol className="path-list">
          {steps.map((step, index) => <LearningStep key={step.skill_id} step={step} index={index} />)}
        </ol>
      )}
    </section>
  );
}