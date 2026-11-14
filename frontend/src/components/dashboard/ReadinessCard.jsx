import Gauge from "../common/Gauge";
import { humanize } from "../../utils/formatters";

/**
 * Dashboard readiness summary (Figma "readiness-summary-card"): the target-role
 * chip, the overall gauge, and a three-up metric row. Every figure is derived
 * from API data; the mock's percentile/peer benchmark has no backend equivalent,
 * so the status line carries the honest signal instead.
 */
export default function ReadinessCard({ readiness, careerName, skills = [], progress = [] }) {
  const score = readiness?.score;
  const measured = typeof score === "number" && readiness?.status !== "not_enough_evidence";
  const gaps = measured
    ? (readiness?.gaps || []).filter(gap => gap.bucket !== "strong")
    : null;
  const coursesDone = progress.filter(row => row.status === "completed").length;
  const tone = !measured ? "warn" : score >= 75 ? "good" : score >= 50 ? "warn" : "low";
  const status = readiness?.status ? humanize(readiness.status) : "Awaiting evidence";

  return (
    <section className="readiness-summary-card">
      <div className="readiness-card-top">
        <h3>Career Readiness</h3>
        {careerName && <span className="badge tone-teal">{careerName}</span>}
      </div>

      <div className="readiness-score-section">
        <Gauge
          value={measured ? score : 0}
          size={130}
          stroke={11}
          tone={tone}
          label={measured ? `Career readiness ${Math.round(score)} percent` : "Career readiness unavailable"}
        >
          <span className="gauge-value">{measured ? Math.round(score) : "–"}<small>/100</small></span>
        </Gauge>
        <div>
          <p className="readiness-overall-label">Overall score</p>
          <p className="readiness-percentile">{status}</p>
        </div>
      </div>

      <div className="readiness-metrics-row">
        <div className="metric-col"><strong>{skills.length}</strong><span>Skills mapped</span></div>
        <div className="metric-col"><strong>{gaps === null ? "—" : gaps.length}</strong><span>Gaps found</span></div>
        <div className="metric-col"><strong>{coursesDone}</strong><span>Courses done</span></div>
      </div>
    </section>
  );
}