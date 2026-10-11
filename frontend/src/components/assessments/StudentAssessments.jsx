import { useEffect, useState } from "react";
import { getAssessments, getAttempt, getAttemptHistory, startAttempt } from "../../services/assessmentApi";
import ExamRoom from "./ExamRoom";
import ExamResult from "./ExamResult";

/* Student entry point: published assessments for the enrolled classroom only
   (the server filters by classroom; an unenrolled account gets 403). Starting
   an attempt is idempotent — an in-progress attempt is resumed, never dented. */
export default function StudentAssessments() {
  const [rows, setRows] = useState([]), [error, setError] = useState("");
  const [busy, setBusy] = useState(false), [active, setActive] = useState(null);
  const [result, setResult] = useState(null), [historyFor, setHistoryFor] = useState(null);

  useEffect(() => {
    getAssessments().then(setRows).catch(e => setError(e.message));
  }, []);

  async function open(assessment, mode) {
    setError(""); setBusy(true);
    try {
      if (mode === "result") {
        const history = await getAttemptHistory(assessment.assessment_id);
        const graded = [...history].reverse().find(a => a.status === "graded");
        if (!graded) { setError("No graded attempt to show yet."); return; }
        setResult(await getAttempt(graded.attempt_id));
        return;
      }
      const attempt = await startAttempt(assessment.assessment_id);
      if (attempt.status === "in_progress") setActive(attempt);
      else setResult(attempt); // finalized on the server (e.g. expired resume)
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  async function toggleHistory(assessment) {
    if (historyFor?.assessment_id === assessment.assessment_id) { setHistoryFor(null); return; }
    try { setHistoryFor({ assessment_id: assessment.assessment_id, rows: await getAttemptHistory(assessment.assessment_id) }); }
    catch (e) { setError(e.message); }
  }

  if (active) return (
    <ExamRoom
      attempt={active}
      onSubmitted={payload => { setActive(null); setResult(payload); }}
      onExit={() => setActive(null)}
    />
  );
  if (result) return (
    <ExamResult attempt={result} onBack={() => setResult(null)} />
  );

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h2>Assessments in your classroom</h2>
          <p className="section-intro">Your teacher&apos;s published tests. Scores feed your skill evidence once graded.</p>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      {rows.length ? (
        <div className="list">
          {rows.map(row => (
            <div className="assessment-row" key={row.assessment_id}>
              <div className="list-row">
                <div>
                  <b>{row.title}</b>
                  <small>{row.skill_name} · {row.teacher_name} · {row.question_count} questions · {row.duration_minutes ? `${row.duration_minutes} min` : "no time limit"} · pass at {row.passing_score}%</small>
                </div>
                <span>
                  {row.best_percentage != null ? `Best ${row.best_percentage}%` : row.has_in_progress ? "In progress" : "Not started"}
                  {row.improvement != null ? ` · +${row.improvement}` : ""}
                </span>
                <button className="primary" disabled={busy} onClick={() => open(row, row.has_in_progress || row.best_percentage == null ? "start" : "result")}>
                  {row.has_in_progress ? "Resume" : row.best_percentage == null ? "Start" : "View result"}
                </button>
                {row.best_percentage != null && !row.has_in_progress && (
                  <button className="secondary" disabled={busy} onClick={() => open(row, "start")}>Retake</button>
                )}
                <button className="secondary" onClick={() => toggleHistory(row)}>History</button>
              </div>
              {historyFor?.assessment_id === row.assessment_id && (
                <div className="attempt-history">
                  {historyFor.rows.length ? historyFor.rows.map(attempt => (
                    <div className="list-row" key={attempt.attempt_id}>
                      <div><b>Attempt {attempt.attempt_number}</b><small>{attempt.submitted_at ? `Submitted ${new Date(attempt.submitted_at).toLocaleString()}` : "Not submitted"}</small></div>
                      <span>{attempt.status.replaceAll("_", " ")}</span>
                      <span>{attempt.percentage}%{attempt.violation_count ? ` · ${attempt.violation_count} violation${attempt.violation_count === 1 ? "" : "s"}` : ""}</span>
                      <button className="secondary" disabled={attempt.status !== "graded"} onClick={() => getAttempt(attempt.attempt_id).then(setResult).catch(e => setError(e.message))}>View</button>
                    </div>
                  )) : <p className="muted">No attempts yet.</p>}
                </div>
              )}
            </div>
          ))}
        </div>
      ) : <p className="empty">No assessments have been published for your classroom yet.</p>}
    </section>
  );
}