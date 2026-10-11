import { useEffect, useState } from "react";
import { getAttemptEvents } from "../../services/assessmentApi";

/* Post-submit view. The answer key and explanations are only present in the
   graded payload (the server strips them for in-progress attempts), so this
   component never needs to know whether it "may" reveal them. */
export default function ExamResult({ attempt, onBack }) {
  const [events, setEvents] = useState(null);

  useEffect(() => {
    getAttemptEvents(attempt.attempt_id)
      .then(setEvents)
      .catch(() => setEvents(null)); // event history is supplementary, not required
  }, [attempt.attempt_id]);

  const passed = attempt.passed ?? (attempt.percentage >= attempt.passing_score);
  const effective = attempt.override_percentage ?? attempt.percentage;
  return (
    <section className="panel exam-result">
      <div className="panel-heading">
        <div>
          <h2>{attempt.title} — result</h2>
          <p className="section-intro">
            Attempt {attempt.attempt_number}{attempt.auto_submitted ? " · auto-submitted when time expired" : ""}
          </p>
        </div>
        <button type="button" className="secondary" onClick={onBack}>Back to assessments</button>
      </div>

      <div className="stat-grid">
        <article className="stat-card"><span>Score</span><strong>{effective}%</strong></article>
        <article className="stat-card"><span>Outcome</span><strong className={passed ? "success-text" : "error"}>{passed ? "Passed" : "Needs support"}</strong></article>
        <article className="stat-card"><span>Raw</span><strong>{attempt.raw_score ?? 0} / {attempt.max_score ?? 0}</strong></article>
        <article className="stat-card"><span>Pass mark</span><strong>{attempt.passing_score}%</strong></article>
      </div>
      {attempt.override_percentage != null && (
        <p className="muted">Your teacher overrode the automated score from {attempt.percentage}% to {attempt.override_percentage}%.{attempt.override_reason ? ` Reason: ${attempt.override_reason}` : ""}</p>
      )}
      {attempt.violation_count > 0 && (
        <p className="muted">
          {attempt.violation_count} exam-rule violation{attempt.violation_count === 1 ? "" : "s"} recorded{attempt.violation_limit_reached ? " (limit reached)" : ""} —
          your teacher can review the event list below. Violations do not change your grade.
        </p>
      )}
      {events?.events?.length > 0 && (
        <details className="exam-events">
          <summary>Recorded exam events ({events.events.length})</summary>
          <div className="list">
            {events.events.map(event => (
              <div className="list-row" key={event.event_id}>
                <div><b>{event.event_type.replaceAll("_", " ")}</b>{event.detail ? <small>{event.detail}</small> : null}</div>
                <span>{new Date(event.occurred_at).toLocaleTimeString()}</span>
              </div>
            ))}
          </div>
        </details>
      )}
      {attempt.improvement != null && <p className="muted">You improved {attempt.improvement} points over your attempts.</p>}

      <h3>Answer review</h3>
      <div className="list">
        {(attempt.questions || []).map((question, i) => (
          <div className={`exam-review${question.is_correct ? " correct" : " incorrect"}`} key={question.question_id}>
            <div>
              <b>Q{i + 1}. {question.prompt}</b>
              <small>
                Your answer: {question.chosen_option == null ? "not answered" : question.options?.[question.chosen_option]}
                {" · "}Correct: {question.options?.[question.correct_option]}
              </small>
              {question.explanation && <small>{question.explanation}</small>}
            </div>
            <span>{question.is_correct ? `+${question.marks_awarded ?? question.marks}` : (question.marks_awarded ? `${question.marks_awarded}` : "0")} / {question.marks}</span>
          </div>
        ))}
      </div>

      {attempt.next_step && (
        <p className="muted">Next step: focus on <b>{attempt.next_step.skill_name}</b> — {attempt.next_step.reason}</p>
      )}
    </section>
  );
}
