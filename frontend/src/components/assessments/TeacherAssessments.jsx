import { useEffect, useState } from "react";
import {
  addQuestion, createAssessment, deleteQuestion, getAssessmentResults,
  getTeacherAssessment, getTeacherAssessments, getTeacherAttemptEvents,
  overrideAttempt, publishAssessment, unpublishAssessment,
} from "../../services/assessmentApi";
import { getSkillGraph } from "../../services/graphApi";
import { request } from "../../services/api";

/* Teacher authoring + results workspace. Every call is re-authorized against
   classrooms this teacher owns, so ids from another teacher 404 server-side —
   this UI is a convenience layer, not the permission boundary. */
export default function TeacherAssessments({ onRefresh }) {
  const [rows, setRows] = useState([]), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const [results, setResults] = useState(null), [creating, setCreating] = useState(false);
  const [detail, setDetail] = useState(null), [events, setEvents] = useState(null);

  const load = () => getTeacherAssessments().then(setRows).catch(e => setError(e.message));
  useEffect(() => { load(); }, []);

  async function toggle(row) {
    setBusy(true); setError("");
    try {
      await (row.status === "published" ? unpublishAssessment(row.assessment_id) : publishAssessment(row.assessment_id));
      await load(); onRefresh?.();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  async function openResults(row) {
    setError(""); setEvents(null);
    try { setResults(await getAssessmentResults(row.assessment_id)); setDetail(null); }
    catch (e) { setError(e.message); }
  }

  async function openDetail(row) {
    setError(""); setResults(null); setEvents(null);
    try { setDetail(await getTeacherAssessment(row.assessment_id)); }
    catch (e) { setError(e.message); }
  }

  async function viewEvents(attemptId) {
    const assessmentId = detail?.assessment_id ?? results?.assessment_id;
    if (!assessmentId) return;
    try { setEvents(await getTeacherAttemptEvents(assessmentId, attemptId)); }
    catch (e) { setError(e.message); }
  }

  async function applyOverride(assessmentId, attemptId, form) {
    const percentage = Number(form.percentage);
    if (!form.reason.trim() || Number.isNaN(percentage)) { setError("Override needs a percentage and a reason."); return; }
    setError("");
    try {
      await overrideAttempt(assessmentId, attemptId, { override_percentage: percentage, reason: form.reason.trim() });
      if (results) setResults(await getAssessmentResults(assessmentId));
    } catch (e) { setError(e.message); }
  }

  return (
    <>
      {error && <p className="error">{error}</p>}
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Manage assessments</h2>
            <p className="section-intro">Assessment data is scoped to your assigned classrooms.</p>
          </div>
          <button type="button" className="primary" onClick={() => setCreating(value => !value)}>
            {creating ? "Close" : "New assessment"}
          </button>
        </div>
        {creating && <CreateAssessmentForm onCreated={async () => { setCreating(false); await load(); onRefresh?.(); }} onError={setError} />}
        {rows.length ? (
          <div className="list">
            {rows.map(row => (
              <div className="list-row" key={row.assessment_id}>
                <div>
                  <b>{row.title}</b>
                  <small>{row.classroom_name} · {row.skill_name} · {row.question_count} questions · pass at {row.passing_score}%</small>
                </div>
                <span>{row.status} · {row.attempt_count} attempts</span>
                <button type="button" className="secondary" disabled={busy} onClick={() => toggle(row)}>
                  {row.status === "published" ? "Unpublish" : "Publish"}
                </button>
                <button type="button" className="secondary" onClick={() => openDetail(row)}>Questions</button>
                <button type="button" className="secondary" onClick={() => openResults(row)}>Results</button>
              </div>
            ))}
          </div>
        ) : <p className="empty">No assessments yet — create one, add questions, then publish.</p>}
      </section>

      {detail && <QuestionManager detail={detail} setDetail={setDetail} onError={setError} onChanged={load} />}
      {results && <ResultsPanel results={results} events={events} onViewEvents={viewEvents} onOverride={applyOverride} onClose={() => { setResults(null); setEvents(null); }} />}
    </>
  );
}

/* Draft-first authoring: skill comes from the reference graph, classroom from
   the teacher's own roster — both fetched, never free-typed ids. */
function CreateAssessmentForm({ onCreated, onError }) {
  const [form, setForm] = useState({
    title: "", description: "", skill_id: "", classroom_id: "",
    duration_minutes: "30", passing_score: "60",
    fullscreen_required: true, tab_switch_monitoring: true, max_violations: "",
  });
  const [skills, setSkills] = useState([]), [rooms, setRooms] = useState([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getSkillGraph().then(graph => setSkills((graph.nodes || []).filter(n => n.group === "skill")))
      .catch(() => setSkills([]));
    request("/teacher/classrooms").then(setRooms).catch(() => setRooms([]));
  }, []);

  const set = (field, value) => setForm(current => ({ ...current, [field]: value }));

  async function submit(event) {
    event.preventDefault(); setBusy(true); onError("");
    try {
      await createAssessment({
        title: form.title.trim(),
        description: form.description.trim() || null,
        skill_id: Number(form.skill_id),
        classroom_id: Number(form.classroom_id),
        duration_minutes: form.duration_minutes ? Number(form.duration_minutes) : null,
        passing_score: Number(form.passing_score),
        fullscreen_required: form.fullscreen_required,
        tab_switch_monitoring: form.tab_switch_monitoring,
        max_violations: form.max_violations ? Number(form.max_violations) : null,
      });
      onCreated();
    } catch (e) { onError(e.message); } finally { setBusy(false); }
  }

  return (
    <form className="stack assessment-form" onSubmit={submit}>
      <label>Title<input required value={form.title} onChange={e => set("title", e.target.value)} maxLength="255" /></label>
      <label>Description<textarea value={form.description} onChange={e => set("description", e.target.value)} rows="2" /></label>
      <div className="inline-form">
        <label>Skill
          <select required value={form.skill_id} onChange={e => set("skill_id", e.target.value)}>
            <option value="">Choose…</option>
            {skills.map(skill => <option key={skill.id} value={String(skill.id).replace("skill:", "")}>{skill.name}</option>)}
          </select>
        </label>
        <label>Classroom
          <select required value={form.classroom_id} onChange={e => set("classroom_id", e.target.value)}>
            <option value="">Choose…</option>
            {rooms.map(room => <option key={room.classroom_id} value={room.classroom_id}>{room.name} ({room.student_count} {room.student_count === 1 ? "student" : "students"})</option>)}
          </select>
        </label>
      </div>
      <div className="inline-form">
        <label>Duration (minutes)<input type="number" min="1" max="600" value={form.duration_minutes} onChange={e => set("duration_minutes", e.target.value)} /></label>
        <label>Passing score (%)<input type="number" min="0" max="100" step="0.5" value={form.passing_score} onChange={e => set("passing_score", e.target.value)} /></label>
        <label>Max violations (optional)<input type="number" min="1" max="100" value={form.max_violations} onChange={e => set("max_violations", e.target.value)} /></label>
      </div>
      <div className="inline-form">
        <label className="checkbox-label"><input type="checkbox" checked={form.fullscreen_required} onChange={e => set("fullscreen_required", e.target.checked)} /> Require fullscreen</label>
        <label className="checkbox-label"><input type="checkbox" checked={form.tab_switch_monitoring} onChange={e => set("tab_switch_monitoring", e.target.checked)} /> Monitor tab switches</label>
      </div>
      <button className="primary" disabled={busy}>{busy ? "Creating…" : "Create draft"}</button>
    </form>
  );
}

/* Question editor: drafts are editable, published assessments are locked
   until unpublished — the same rule the server enforces. */
function QuestionManager({ detail, setDetail, onError, onChanged }) {
  const draft = detail.status === "draft";
  const [form, setForm] = useState({
    question_type: "multiple_choice", prompt: "", options: "A, B, C, D",
    correct_option: "0", difficulty: "medium", marks: "5", explanation: "",
  });
  const [busy, setBusy] = useState(false);
  const set = (field, value) => setForm(current => ({ ...current, [field]: value }));

  async function submit(event) {
    event.preventDefault(); setBusy(true); onError("");
    try {
      const options = form.question_type === "true_false"
        ? ["True", "False"]
        : form.options.split(",").map(option => option.trim()).filter(Boolean);
      await addQuestion(detail.assessment_id, {
        question_type: form.question_type,
        prompt: form.prompt.trim(),
        options,
        correct_option: Number(form.correct_option),
        difficulty: form.difficulty,
        marks: Number(form.marks),
        explanation: form.explanation.trim() || null,
      });
      setDetail(await getTeacherAssessment(detail.assessment_id));
      onChanged?.();
      setForm(current => ({ ...current, prompt: "", explanation: "" }));
    } catch (e) { onError(e.message); } finally { setBusy(false); }
  }

  async function remove(questionId) {
    onError("");
    try {
      await deleteQuestion(detail.assessment_id, questionId);
      setDetail(await getTeacherAssessment(detail.assessment_id));
      onChanged?.();
    } catch (e) { onError(e.message); }
  }

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h2>Questions — {detail.title}</h2>
          <p className="section-intro">{draft ? "Draft: questions are editable." : "Published: unpublish to edit questions."}</p>
        </div>
      </div>
      {detail.questions.length ? (
        <div className="list">
          {detail.questions.map((question, i) => (
            <div className="list-row" key={question.question_id}>
              <div>
                <b>Q{i + 1}. {question.prompt}</b>
                <small>{question.question_type.replaceAll("_", " ")} · {question.difficulty} · answer: {question.options?.[question.correct_option]} · {question.marks} marks</small>
              </div>
              {draft && <button type="button" className="secondary" disabled={busy} onClick={() => remove(question.question_id)}>Delete</button>}
            </div>
          ))}
        </div>
      ) : <p className="empty">No questions yet.</p>}
      {draft && (
        <form className="stack assessment-form" onSubmit={submit}>
          <label>Prompt<input required value={form.prompt} onChange={e => set("prompt", e.target.value)} maxLength="2000" /></label>
          <div className="inline-form">
            <label>Type
              <select value={form.question_type} onChange={e => set("question_type", e.target.value)}>
                <option value="multiple_choice">Multiple choice</option>
                <option value="true_false">True / false</option>
              </select>
            </label>
            <label>Difficulty
              <select value={form.difficulty} onChange={e => set("difficulty", e.target.value)}>
                <option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option>
              </select>
            </label>
            <label>Marks<input type="number" min="0.5" max="100" step="0.5" value={form.marks} onChange={e => set("marks", e.target.value)} /></label>
          </div>
          {form.question_type === "multiple_choice" ? (
            <label>Options (comma-separated)<input required value={form.options} onChange={e => set("options", e.target.value)} /></label>
          ) : <p className="muted">True/false options are fixed.</p>}
          <label>Correct option index (0-based)
            <input type="number" min="0" max={form.question_type === "true_false" ? "1" : "5"} required value={form.correct_option} onChange={e => set("correct_option", e.target.value)} />
          </label>
          <label>Explanation (shown to students after grading)<input value={form.explanation} onChange={e => set("explanation", e.target.value)} maxLength="2000" /></label>
          <button className="primary" disabled={busy}>{busy ? "Adding…" : "Add question"}</button>
        </form>
      )}
    </section>
  );
}

/* Class-level results: aggregates, per-student rows with violation counts,
   per-attempt event history, and auditable overrides. */
function ResultsPanel({ results, events, onViewEvents, onOverride, onClose }) {
  const [overrideFor, setOverrideFor] = useState(null);
  const [form, setForm] = useState({ percentage: "", reason: "" });
  const aggregates = results.aggregates || {};

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h2>Results — {results.title}</h2>
          <p className="section-intro">
            {aggregates.attempted_count ?? 0} of {aggregates.student_count ?? 0} students attempted ·
            {" "}class average {aggregates.class_average ?? "—"}% · pass rate {aggregates.pass_rate ?? "—"}% ·
            {" "}{aggregates.total_violations ?? 0} recorded violations
          </p>
        </div>
        <button type="button" className="secondary" onClick={onClose}>Close</button>
      </div>
      {aggregates.needs_support?.length ? (
        <p className="muted">Needs support: {aggregates.needs_support.join(", ")}</p>
      ) : null}
      <div className="list">
        {results.students.map(row => (
          <div className="result-row" key={row.student_id}>
            <div className="list-row">
              <div>
                <b>{row.full_name}</b>
                <small>
                  {row.attempts} attempt{row.attempts === 1 ? "" : "s"} ·
                  {" "}{row.best_percentage != null ? `best ${row.best_percentage}%` : "not attempted"}
                  {row.violation_count ? ` · ${row.violation_count} violation${row.violation_count === 1 ? "" : "s"}` : ""}
                </small>
              </div>
              <span>{row.status.replaceAll("_", " ")}</span>
              {row.latest_attempt_id && (
                <button type="button" className="secondary" onClick={() => onViewEvents(row.latest_attempt_id)}>Events</button>
              )}
              {row.best_percentage != null && (
                <button type="button" className="secondary" onClick={() => {
                  setOverrideFor(overrideFor === row.latest_attempt_id ? null : row.latest_attempt_id);
                  setForm({ percentage: "", reason: "" });
                }}>Override</button>
              )}
            </div>
            {overrideFor === row.latest_attempt_id && (
              <form className="inline-form override-form" onSubmit={event => {
                event.preventDefault();
                onOverride(results.assessment_id, row.latest_attempt_id, form).then(() => setOverrideFor(null)).catch(() => {});
              }}>
                <label>New score (%)
                  <input type="number" min="0" max="100" step="0.5" required value={form.percentage}
                         onChange={e => setForm(current => ({ ...current, percentage: e.target.value }))} />
                </label>
                <label>Reason
                  <input required maxLength="255" value={form.reason}
                         onChange={e => setForm(current => ({ ...current, reason: e.target.value }))} />
                </label>
                <button className="primary">Apply override</button>
              </form>
            )}
          </div>
        ))}
        {!results.students.length && <p className="empty">No students are assigned to this classroom yet.</p>}
      </div>
      {events && (
        <div className="teacher-detail">
          <h3>Exam events — attempt #{events.attempt_id}</h3>
          <p className="muted">{events.violation_count} violation{events.violation_count === 1 ? "" : "s"}{events.violation_limit_reached ? " (limit reached)" : ""}. Violations are a review signal — they never delete a grade.</p>
          {events.events.length ? (
            <div className="list">
              {events.events.map(event => (
                <div className="list-row" key={event.event_id}>
                  <div><b>{event.event_type.replaceAll("_", " ")}</b>{event.detail ? <small>{event.detail}</small> : null}</div>
                  <span>{new Date(event.occurred_at).toLocaleString()}</span>
                </div>
              ))}
            </div>
          ) : <p className="muted">No events recorded for this attempt.</p>}
        </div>
      )}
      {Object.keys(aggregates.difficulty_performance || {}).length > 0 && (
        <div className="teacher-detail">
          <h3>Performance by difficulty</h3>
          <div className="list">
            {Object.entries(aggregates.difficulty_performance).map(([bucket, percent]) => (
              <div className="list-row" key={bucket}><b>{bucket}</b><span>{percent}% correct</span></div>
            ))}
          </div>
        </div>
      )}
      {results.question_stats?.length > 0 && (
        <div className="teacher-detail">
          <h3>Question breakdown</h3>
          <div className="list">
            {results.question_stats.map(question => (
              <div className="list-row" key={question.question_id}>
                <div><b>{question.prompt}</b><small>{question.difficulty} · answered {question.times_answered}×</small></div>
                <span>{question.correct_rate}% correct</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
