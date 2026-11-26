export default function TeacherDashboard({ data, greeting, onNavigate }) {
  const assessments = data?.assessment_summary || {};
  // Get responsive grid columns based on screen width
  const getGridColumns = () => {
    const width = typeof window !== 'undefined' ? window.innerWidth : 1366;
    if (width >= 1366) return '5';
    if (width >= 1024) return '4';
    if (width >= 768) return '3';
    if (width >= 375) return '2';
    return '1';
  };
  return <>
    <div className="dashboard-greeting-header"><div className="greeting-text-wrap"><h1>{greeting}</h1><p>Classroom aggregates and learning signals from classes assigned to you.</p></div><div className="dashboard-header-actions"><button className="secondary" onClick={() => onNavigate("students")}>View students</button></div></div>
    <div className="stat-grid" style={{ gridTemplateColumns: getGridColumns() + "fr" }}><Stat label="Assigned classrooms" value={data?.classrooms?.length ?? "—"}/><Stat label="Students" value={data?.student_count ?? "—"}/><Stat label="Average readiness" value={data?.average_readiness == null ? "—" : `${data.average_readiness}%`}/><Stat label="Graded attempts" value={assessments.graded_attempt_count ?? "—"}/></div>
    <div className="dashboard-columns"><section className="panel"><h2>Assigned classrooms</h2>{data?.classrooms?.length ? <div className="list">{data.classrooms.map(room => <div className="list-row" key={room.classroom_id}><b>{room.name}</b><span>{room.student_count} {room.student_count === 1 ? "student" : "students"}</span><span className="text-sm text-muted-foreground">Career: {room.career_role || "Not assigned"}</span><button className="secondary" onClick={() => onNavigate("students")}>View roster</button></div>)}</div> : <p className="muted">No classrooms are assigned to you yet.</p>}</section>
      <section className="panel"><h2>Students needing support</h2>{data?.support_students?.length ? <div className="list">{data.support_students.map(student => <div className="list-row" key={student.student_id}><span>Student #{student.student_id}</span><span>{student.readiness}% readiness</span><span>{student.status.replaceAll("_", " ")}</span></div>)}</div> : <p className="muted">No students currently meet the support threshold, or there is no readiness evidence.</p>}</section></div>
    <div className="dashboard-columns"><SignalPanel title="Demonstrated skill signals" rows={data?.skill_signals} render={row => <><b>{row.skill_name}</b><span>{row.student_count} {row.student_count === 1 ? "student" : "students"} · {row.average_proficiency}% average proficiency</span></>}/><SignalPanel title="Aggregate skill gaps" rows={data?.common_gaps} render={row => <><b>{row.skill_name}</b><span>{row.student_count} {row.student_count === 1 ? "student" : "students"} below target</span></>}/></div>
    <div className="dashboard-columns"><SignalPanel title="Assessment activity" rows={assessments.assessments} render={row => <><b>{row.title}</b><span>{row.skill_name} · {row.classroom_name} · {row.graded_attempts} graded · {row.average_percentage == null ? "No graded scores" : `${row.average_percentage}% average`}</span></>}/>
      <section className="panel"><h2>Learning progress signals</h2>{Object.entries(data?.learning_progress || {}).length ? <div className="list">{Object.entries(data.learning_progress).map(([status, count]) => <div className="list-row" key={status}><b>{status.replaceAll("_", " ")}</b><span>{count} resource records</span></div>)}</div> : <p className="muted">No tracked learning progress in your classrooms.</p>}<h3>Evidence sources</h3><p>{data?.evidence_sources?.map(item => `${item.source}: ${item.count}`).join(" · ") || "No skill evidence recorded."}</p></section></div>
    <section className="panel"><h2>Assessment management</h2><p>Create and manage assessments assigned to your classrooms.</p><button className="primary" onClick={() => onNavigate("assessments")}>Manage assessments</button></section>
  </>;
}
function Stat({ label, value }) { return <article className="stat-card"><span>{label}</span><strong>{value}</strong></article>; }
function SignalPanel({ title, rows = [], render }) { return <section className="panel"><h2>{title}</h2>{rows.length ? <div className="list">{rows.map((row, i) => <div className="list-row" key={row.assessment_id || row.title || row.skill_name || i}>{render(row)}</div>)}</div> : <p className="muted">No data recorded yet.</p>}</section>; }
