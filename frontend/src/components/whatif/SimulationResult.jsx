import Gauge from "../common/Gauge";
import { priorityOf, priorityTone } from "../../utils/formatters";

/**
 * Result of a what-if simulation: before/after readiness plus the requirements
 * that the improvement would still leave open.
 */
export default function SimulationResult({ result, onReset }) {
  if (!result) return null;
  const { current_score, simulated_score, delta, gaps = [] } = result;
  const tone = simulated_score >= 75 ? "good" : simulated_score >= 50 ? "warn" : "low";

  return (
    <section className="simulation-result">
      <div className="simulation-head">
        <Gauge value={simulated_score} size={128} stroke={11} tone={tone} label={`Simulated readiness ${simulated_score} percent`}>
          <span className="gauge-value">{simulated_score}<small>%</small></span>
          <span className="gauge-caption">simulated</span>
        </Gauge>
        <div className="simulation-body">
          <h2>Projected readiness</h2>
          <p className="muted">From {current_score}% to {simulated_score}%.</p>
          <p className={delta >= 0 ? "delta is-up" : "delta is-down"}>{delta >= 0 ? "+" : ""}{delta} points</p>
          {onReset && <button type="button" className="secondary" onClick={onReset}>Reset</button>}
        </div>
      </div>
      {gaps.length > 0 && (
        <>
          <h3 className="simulation-subhead">Still open after this improvement</h3>
          <ul className="requirement-list">
            {gaps.map(item => (
              <li className="requirement-row" key={item.skill_id}>
                <div className="requirement-head">
                  <b>{item.skill_name}</b>
                  <span className={`badge tone-${priorityTone(item.bucket)}`}>{priorityOf(item.bucket)}</span>
                </div>
                <div className="requirement-values">
                  <span>Current {Math.round((item.proficiency || 0) * 100)}%</span>
                  <span>Target {Math.round((item.target_proficiency || 0) * 100)}%</span>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}