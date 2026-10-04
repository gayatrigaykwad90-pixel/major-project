import { useState } from "react";

export default function SkillGapAnalysisView({
  targetRole = "ML Engineer",
  onBuildLearningPath,
}) {
  const [filter, setFilter] = useState("all");

  const gapOverviewSkills = [
    { name: "MLOps / Deployment", current: 12, target: 70, priority: "Critical", tone: "critical" },
    { name: "Docker & Kubernetes", current: 20, target: 65, priority: "Critical", tone: "critical" },
    { name: "System Design", current: 30, target: 65, priority: "High", tone: "high" },
    { name: "SQL (Advanced)", current: 58, target: 75, priority: "High", tone: "high" },
    { name: "Cloud (AWS/GCP)", current: 48, target: 70, priority: "High", tone: "high" },
    { name: "Machine Learning", current: 61, target: 80, priority: "Medium", tone: "medium" },
    { name: "Deep Learning", current: 55, target: 75, priority: "Medium", tone: "medium" },
  ];

  const fullSkillRows = [
    { skill: "MLOps / Deployment", category: "AI/ML", yourLevel: 12, required: 70, gap: -58, priority: "Critical", tone: "critical", estTime: "10-14 wks", isMet: false },
    { skill: "Docker & Kubernetes", category: "Engineering", yourLevel: 20, required: 65, gap: -45, priority: "Critical", tone: "critical", estTime: "6-8 wks", isMet: false },
    { skill: "System Design", category: "Engineering", yourLevel: 30, required: 65, gap: -35, priority: "High", tone: "high", estTime: "8-10 wks", isMet: false },
    { skill: "SQL (Advanced)", category: "Data", yourLevel: 58, required: 75, gap: -17, priority: "High", tone: "high", estTime: "3-4 wks", isMet: false },
    { skill: "Cloud (AWS/GCP)", category: "Engineering", yourLevel: 48, required: 70, gap: -22, priority: "High", tone: "high", estTime: "4-6 wks", isMet: false },
    { skill: "Machine Learning", category: "AI/ML", yourLevel: 61, required: 80, gap: -19, priority: "Medium", tone: "medium", estTime: "5-7 wks", isMet: false },
    { skill: "Deep Learning", category: "AI/ML", yourLevel: 55, required: 75, gap: -20, priority: "Medium", tone: "medium", estTime: "6-8 wks", isMet: false },
    { skill: "Python", category: "Programming", yourLevel: 90, required: 90, gap: 0, priority: "Met", tone: "met", estTime: "—", isMet: true },
    { skill: "Statistics", category: "Mathematics", yourLevel: 78, required: 75, gap: 3, priority: "Met", tone: "met", estTime: "—", isMet: true },
    { skill: "Git & Version Control", category: "Programming", yourLevel: 92, required: 70, gap: 22, priority: "Met", tone: "met", estTime: "—", isMet: true },
    { skill: "Data Visualization", category: "Data", yourLevel: 74, required: 60, gap: 14, priority: "Met", tone: "met", estTime: "—", isMet: true },
    { skill: "Communication", category: "Soft Skills", yourLevel: 60, required: 70, gap: 10, priority: "Met", tone: "met", estTime: "—", isMet: true },
  ];

  const filteredRows = fullSkillRows.filter((r) => {
    if (filter === "gaps") return !r.isMet;
    if (filter === "met") return r.isMet;
    return true;
  });

  return (
    <div className="gap-analysis-page">
      {/* Header */}
      <div className="gap-analysis-header">
        <div>
          <h2>Skill Gap Analysis</h2>
          <p className="gap-analysis-subtitle">
            Target role: {targetRole} · Last updated today
          </p>
        </div>
        <button
          type="button"
          className="primary btn-build-path"
          onClick={onBuildLearningPath}
        >
          Build learning path →
        </button>
      </div>

      {/* 4 Stat Summary Cards (Screens 13) */}
      <div className="gap-stats-grid">
        <div className="gap-stat-card tone-critical">
          <strong className="gap-stat-number">2</strong>
          <span className="gap-stat-label">Critical gaps</span>
        </div>
        <div className="gap-stat-card tone-high">
          <strong className="gap-stat-number">3</strong>
          <span className="gap-stat-label">High priority</span>
        </div>
        <div className="gap-stat-card tone-medium">
          <strong className="gap-stat-number">2</strong>
          <span className="gap-stat-label">Medium priority</span>
        </div>
        <div className="gap-stat-card tone-met">
          <strong className="gap-stat-number">5</strong>
          <span className="gap-stat-label">Skills met</span>
        </div>
      </div>

      {/* Gap Overview Card with Bars (Screen 13) */}
      <div className="gap-overview-card">
        <div className="gap-overview-header">
          <h3>Gap Overview</h3>
          <span className="gap-overview-pts">Total gap score: 216 pts to close</span>
        </div>

        <div className="gap-overview-list">
          {gapOverviewSkills.map((item) => {
            const pct = Math.round((item.current / item.target) * 100);
            return (
              <div key={item.name} className="gap-overview-row">
                <div className="gap-overview-name-col">
                  <span>{item.name}</span>
                </div>
                <div className="gap-overview-bar-col">
                  <div className={`gap-bar-track tone-${item.tone}`}>
                    <div
                      className="gap-bar-fill"
                      style={{ width: `${Math.min(100, Math.max(8, pct))}%` }}
                    />
                  </div>
                </div>
                <div className="gap-overview-score-col">
                  <span className="score-numbers">{item.current} / {item.target}</span>
                  <span className={`badge tone-${item.tone}`}>{item.priority}</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Filter Tabs (Screens 13 & 14) */}
      <div className="gap-filter-pills">
        <button
          type="button"
          className={`filter-pill ${filter === "all" ? "is-active" : ""}`}
          onClick={() => setFilter("all")}
        >
          All
        </button>
        <button
          type="button"
          className={`filter-pill ${filter === "gaps" ? "is-active" : ""}`}
          onClick={() => setFilter("gaps")}
        >
          Gaps only
        </button>
        <button
          type="button"
          className={`filter-pill ${filter === "met" ? "is-active" : ""}`}
          onClick={() => setFilter("met")}
        >
          Met
        </button>
      </div>

      {/* Detailed 7-Column Table (Screens 14 & 15) */}
      <div className="gap-table-card">
        <table className="gap-analysis-table">
          <thead>
            <tr>
              <th>SKILL</th>
              <th>CATEGORY</th>
              <th>YOUR LEVEL</th>
              <th>REQUIRED</th>
              <th>GAP</th>
              <th>PRIORITY</th>
              <th>EST. TIME</th>
            </tr>
          </thead>
          <tbody>
            {filteredRows.map((row) => (
              <tr key={row.skill}>
                <td className="cell-skill-name">
                  <strong>{row.skill}</strong>
                </td>
                <td className="cell-category">{row.category}</td>
                <td className="cell-level">
                  <div className="inline-level-wrap">
                    <div className={`mini-level-bar tone-${row.tone}`}>
                      <div
                        className="mini-level-fill"
                        style={{ width: `${Math.min(100, row.yourLevel)}%` }}
                      />
                    </div>
                    <span className="mini-level-num">{row.yourLevel}</span>
                  </div>
                </td>
                <td className="cell-required">{row.required}</td>
                <td className="cell-gap">
                  <span className={`gap-diff-badge tone-${row.tone}`}>
                    {row.gap > 0 ? `+${row.gap}` : row.gap === 0 ? "+0" : `${row.gap}`}
                  </span>
                </td>
                <td className="cell-priority">
                  <span className={`badge tone-${row.tone}`}>{row.priority}</span>
                </td>
                <td className="cell-est-time">{row.estTime}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
