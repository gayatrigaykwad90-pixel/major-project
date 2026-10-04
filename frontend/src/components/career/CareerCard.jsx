import Gauge from "../common/Gauge";
import { readinessFromGaps } from "../../utils/formatters";

/**
 * Career tile from the browser grid. `requirements` (the career's gap list) is
 * optional: when supplied we score the student's fit with the same formula the
 * backend readiness algorithm uses; otherwise we prompt to set the target first.
 */
export default function CareerCard({ career, selected = false, requirements = null, onSelect, onViewRequirements }) {
  const scored = Array.isArray(requirements);
  const fit = scored ? readinessFromGaps(requirements) : null;
  const tone = fit == null ? "warn" : fit >= 75 ? "good" : fit >= 50 ? "warn" : "low";

  return (
    <article className={selected ? "career-card selected" : "career-card"}>
      <div className="career-card-head">
        <div>
          <h3>{career.name}</h3>
          {career.category && <p className="career-category">{career.category}</p>}
        </div>
        {selected && <span className="badge tone-teal">Current target</span>}
      </div>
      {scored && (
        <div className="career-fit">
          <Gauge value={fit} size={74} stroke={7} tone={tone} label={`Your fit ${fit} percent`}>
            <span className="gauge-value is-small">{fit}%</span>
          </Gauge>
          <div>
            <p className="career-fit-label">Your fit</p>
            <p className="muted">{requirements.filter(item => item.bucket !== "strong").length} requirements to close</p>
          </div>
        </div>
      )}
      <p className="career-copy">{career.description || "Explore the skills and learning areas for this role."}</p>
      <div className="career-actions">
        {onViewRequirements && <button type="button" className="link-button" onClick={() => onViewRequirements(career.id)}>View requirements →</button>}
        {onSelect && !selected && <button type="button" className="secondary" onClick={() => onSelect(career.id)}>Set as target</button>}
      </div>
    </article>
  );
}