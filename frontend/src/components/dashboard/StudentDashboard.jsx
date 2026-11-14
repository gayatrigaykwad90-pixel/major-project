import ReadinessCard from "./ReadinessCard";
import SkillAreasCard from "./SkillAreasCard";
import TopSkillGaps from "./TopSkillGaps";
import RecentActivity from "./RecentActivity";
import AiCoachBanner from "./AiCoachBanner";
import DashboardShortcuts from "./DashboardShortcuts";

export default function StudentDashboard({ data, careerName, skills, readiness, gaps, progress, resources, greeting, onNavigate }) {
  const activity = progress.filter(row => row.updated_at || row.created_at)
    .map(row => ({ id: row.id, at: row.updated_at || row.created_at, status: row.status,
      title: resources.find(resource => resource.id === row.resource_id)?.title || `Resource #${row.resource_id ?? "custom"}` }))
    .sort((a, b) => new Date(b.at) - new Date(a.at)).slice(0, 6);
  const readinessValue = data?.readiness || readiness;
  const gapItems = data?.gaps?.length ? data.gaps : gaps;
  const path = data?.learning_path || [];
  return <>
    <div className="dashboard-greeting-header"><div className="greeting-text-wrap"><h1>{greeting}{careerName ? `, ${careerName}` : ""}</h1><p>Your dashboard uses your career target, skill evidence, and learning activity.</p></div>
      <div className="dashboard-header-actions"><button className="secondary" onClick={() => onNavigate("resume")}>Update résumé</button><button className="primary" onClick={() => onNavigate("path")}>My learning path</button></div></div>
    <div className="dashboard-top-row"><ReadinessCard readiness={readinessValue} careerName={careerName} skills={skills} progress={progress}/><SkillAreasCard skills={data?.strengths?.length ? data.strengths : skills} onViewAll={() => onNavigate("skills")}/></div>
    <div className="dashboard-columns">
      <section className="panel"><h2>Learn First</h2>{data?.learn_first ? <><strong>{data.learn_first.skill_name}</strong><p>{data.learn_first.reason || "First unmet skill in your prerequisite-aware learning path."}</p><button className="link-button" onClick={() => onNavigate("path")}>Open learning path →</button></> : <p className="muted">{careerName ? `Add supporting evidence to get a next skill recommendation for ${careerName}.` : "Choose a career target to get a next skill recommendation."}</p>}</section>
      <section className="panel"><h2>Evidence</h2><strong>{data?.evidence?.count ?? skills.reduce((sum, skill) => sum + (skill.evidence_count || 0), 0)} evidence records</strong><p className="muted">Counts are from your saved skill evidence.</p></section>
    </div>
    <div className="dashboard-middle-row"><TopSkillGaps gaps={gapItems} careerName={careerName} readinessStatus={readinessValue?.status} onFullAnalysis={() => onNavigate("gap")} onAction={() => onNavigate("recommendations")}/><RecentActivity activity={activity}/></div>
    <section className="panel"><h2>Assessment results</h2>{(data?.assessments || []).length ? <div className="list">{data.assessments.map(row => <div className="list-row" key={row.assessment_id}><b>{row.title}</b><span>{row.skill_name}</span><span>{row.best_percentage == null ? (row.has_in_progress ? "In progress" : "Not attempted") : `${row.best_percentage}% best`}</span><span>{row.attempt_count} attempts</span></div>)}</div> : <p className="muted">No published classroom assessments are available.</p>}</section>
    {path.length > 0 && <section className="panel"><h2>Next in your learning path</h2><div className="list">{path.map((step, i) => <div className="list-row" key={step.skill_id}><b>{i + 1}. {step.skill_name}</b><span>{step.reason || "Recommended skill"}</span></div>)}</div></section>}
    {data?.progress && <p className="muted">Learning activity: {Object.entries(data.progress).map(([status, count]) => `${status}: ${count}`).join(" · ") || "No progress records yet"}</p>}
    <AiCoachBanner onSimulate={() => onNavigate("whatif")} onAskCoach={() => onNavigate("coach")}/><DashboardShortcuts onNavigate={onNavigate}/>
  </>;
}
