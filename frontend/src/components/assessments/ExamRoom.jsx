import { useCallback, useEffect, useRef, useState } from "react";
import { getAttempt, recordExamEvent, saveAnswers, submitAttempt } from "../../services/assessmentApi";

/* Exam mode: one question at a time, countdown to the server-issued deadline,
   autosave on every change, and best-effort violation reporting. Events are a
   classroom signal, not a security boundary — the server re-derives ownership
   and counts from persisted rows, and a flagged attempt is still graded. */
export default function ExamRoom({ attempt, onSubmitted, onExit }) {
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState(() =>
    Object.fromEntries((attempt.questions || []).map(q => [q.question_id, q.chosen_option ?? null])));
  const [notice, setNotice] = useState(""), [saving, setSaving] = useState(false);
  const [violations, setViolations] = useState(attempt.violation_count || 0);
  const [limitReached, setLimitReached] = useState(!!attempt.violation_limit_reached);
  const [remaining, setRemaining] = useState(() => secondsLeft(attempt));
  const submittedRef = useRef(false);
  const questions = attempt.questions || [];
  const question = questions[index];
  const policy = attempt.exam_policy || {};
  const answered = Object.values(answers).filter(value => value != null).length;

  async function finalize(auto) {
    if (submittedRef.current) return;
    submittedRef.current = true;
    try {
      const payload = await submitAttempt(attempt.attempt_id, payloadAnswers(answers));
      onSubmitted(payload);
    } catch (e) {
      submittedRef.current = false;
      // Canonical contract: a duplicate submit is 409 — recover the stored
      // result rather than double-grading or losing the student's work.
      if (e.code === "ATTEMPT_ALREADY_SUBMITTED") { onSubmitted(await getAttempt(attempt.attempt_id)); return; }
      setNotice(auto ? `Time is up — auto-submit failed: ${e.message}` : e.message);
    }
  }

  /* Countdown + auto-submit: the deadline is server-issued, so drift in this
     tab cannot extend it — the server finalizes expired saves anyway. */
  useEffect(() => {
    if (remaining === null) return undefined;
    const timer = setInterval(() => setRemaining(value => {
      if (value <= 1) { clearInterval(timer); finalize(true); return 0; }
      return value - 1;
    }), 1000);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [remaining === null]);

  const report = useCallback(async (eventType, detail) => {
    try {
      const snapshot = await recordExamEvent(attempt.attempt_id, eventType, detail);
      setViolations(snapshot.violation_count ?? 0);
      setLimitReached(!!snapshot.violation_limit_reached);
    } catch {
      // Monitoring is best-effort in the browser (extensions, headless modes,
      // offline). A rejected event never blocks the student from answering.
    }
  }, [attempt.attempt_id]);

  /* Exam-mode signals: tab/visibility changes and window blur/focus, plus
     fullscreen exit when the assessment requires fullscreen. */
  useEffect(() => {
    const onVisibility = () => report(document.hidden ? "TAB_SWITCH" : "FOCUS_RETURN");
    const onBlur = () => report(policy.fullscreen_required ? "FULLSCREEN_EXIT" : "WINDOW_BLUR");
    const onFocus = () => report("FOCUS_RETURN");
    const onFullscreen = () => { if (!document.fullscreenElement) report("FULLSCREEN_EXIT"); };
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("blur", onBlur);
    window.addEventListener("focus", onFocus);
    document.addEventListener("fullscreenchange", onFullscreen);
    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("blur", onBlur);
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("fullscreenchange", onFullscreen);
    };
  }, [report, policy.fullscreen_required]);

  /* Polite fullscreen request: browsers may refuse (permissions policy, no
     gesture) — the attempt still proceeds; the server records what it sees. */
  useEffect(() => {
    if (!policy.fullscreen_required || document.fullscreenElement) return;
    document.documentElement.requestFullscreen?.().catch(() => {});
  }, [policy.fullscreen_required]);

  async function persist(nextAnswers, { silent } = {}) {
    if (submittedRef.current) return;
    setSaving(true);
    try {
      const payload = await saveAnswers(attempt.attempt_id, payloadAnswers(nextAnswers));
      if (payload.status === "graded") { submittedRef.current = true; onSubmitted(payload); return; }
      if (!silent) setNotice("Answers saved.");
    } catch (e) { if (!silent) setNotice(e.message); } finally { setSaving(false); }
  }

  function choose(optionIndex) {
    const next = { ...answers, [question.question_id]: optionIndex };
    setAnswers(next);
    setNotice("");
    persist(next, { silent: true });
  }

  return (
    <section className="panel exam-room" aria-label={`Exam: ${attempt.title}`}>
      <div className="exam-header">
        <div>
          <h2>{attempt.title}</h2>
          <p className="section-intro">
            Question {index + 1} of {questions.length} · {answered} answered
            {violations > 0 ? ` · ${violations} recorded violation${violations === 1 ? "" : "s"}` : ""}
          </p>
        </div>
        <div className="exam-header-right">
          {remaining !== null && <span className={`exam-timer${remaining < 60 ? " exam-timer-low" : ""}`} role="timer">{fmt(remaining)}</span>}
          <button type="button" className="secondary" onClick={onExit}>Leave exam</button>
        </div>
      </div>

      {(policy.tab_switch_monitoring || policy.fullscreen_required) && (
        <p className="exam-policy-note muted">
          Exam mode is on{policy.fullscreen_required ? ": stay in fullscreen" : ""}
          {policy.tab_switch_monitoring ? " — switching tabs or windows is recorded for your teacher" : ""}.
          {policy.max_violations ? ` The limit is ${policy.max_violations} recorded violations.` : ""}
          {" "}Violations are flagged for review; they never delete your answers or your grade.
        </p>
      )}
      {limitReached && <p className="error" role="alert">Violation limit reached. Your attempt remains submitable and will be graded — the flag is visible to your teacher.</p>}
      {notice && <p className={notice.includes("failed") || notice.includes("expired") ? "error" : "success-text"}>{notice}</p>}

      {question && (
        <article className="exam-question" key={question.question_id}>
          <p className="exam-question-prompt">{question.prompt}</p>
          <div className="exam-options" role="radiogroup" aria-label="Answer options">
            {(question.options || []).map((option, optionIndex) => (
              <button
                type="button"
                key={option}
                role="radio"
                aria-checked={answers[question.question_id] === optionIndex}
                className={`exam-option${answers[question.question_id] === optionIndex ? " selected" : ""}`}
                onClick={() => choose(optionIndex)}
              >
                {option}
              </button>
            ))}
          </div>
        </article>
      )}

      <div className="exam-nav">
        <button type="button" className="secondary" disabled={index === 0} onClick={() => setIndex(i => Math.max(0, i - 1))}>Previous</button>
        <div className="exam-dots">
          {questions.map((q, i) => (
            <button
              type="button"
              key={q.question_id}
              className={`exam-dot${i === index ? " current" : ""}${answers[q.question_id] != null ? " answered" : ""}`}
              aria-label={`Go to question ${i + 1}`}
              onClick={() => setIndex(i)}
            >{i + 1}</button>
          ))}
        </div>
        <button type="button" className="secondary" disabled={index >= questions.length - 1} onClick={() => setIndex(i => Math.min(questions.length - 1, i + 1))}>Next</button>
        <button type="button" className="primary" disabled={saving} onClick={() => { if (window.confirm("Submit your attempt? It will be graded immediately.")) finalize(false); }}>
          Submit attempt
        </button>
      </div>
    </section>
  );
}

function payloadAnswers(answers) {
  return Object.entries(answers)
    .filter(([, chosen]) => chosen != null)
    .map(([question_id, chosen_option]) => ({ question_id: Number(question_id), chosen_option }));
}

function secondsLeft(attempt) {
  if (!attempt.deadline_at) return null;
  const delta = new Date(attempt.deadline_at).getTime() - Date.now();
  return delta > 0 ? Math.ceil(delta / 1000) : 0;
}

function fmt(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60), seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}
