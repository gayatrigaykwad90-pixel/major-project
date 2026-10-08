import { useState } from "react";
import { askAiCoach } from "../../services/aiCoachApi";

const SUGGESTED_QUESTIONS = [
  "What should I learn first?",
  "Why should I learn this skill?",
  "What am I missing for my target career?",
  "How can I improve my weakest skill?",
  "What should I learn next?",
];

export default function AiCoachPanel() {
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [retryMessage, setRetryMessage] = useState("");

  async function sendMessage(value) {
    const message = value.trim();
    if (!message || busy) return;

    setMessages(current => [...current, { role: "student", text: message }]);
    setDraft("");
    setError("");
    setRetryMessage(message);
    setBusy(true);
    try {
      const reply = await askAiCoach(message);
      setMessages(current => [...current, { role: "coach", reply }]);
    } catch (requestError) {
      setError(requestError.message || "AI Coach is temporarily unavailable.");
    } finally {
      setBusy(false);
    }
  }

  function submit(event) {
    event.preventDefault();
    sendMessage(draft);
  }

  return (
    <section className="ai-coach-workspace" aria-label="AI Coach">
      <div className="ai-coach-conversation">
        <div className="ai-coach-log" role="log" aria-live="polite" aria-relevant="additions">
          {!messages.length && !busy && (
            <div className="ai-coach-empty">
              <h2>Ask about your EduGraph data</h2>
              <p>Answers use your recorded skills, career gaps, evidence, and deterministic learning path.</p>
            </div>
          )}
          {messages.map((message, index) => (
            <article className={`ai-coach-message is-${message.role}`} key={`${message.role}-${index}`}>
              <p className="ai-coach-speaker">{message.role === "student" ? "You" : "EduGraph Coach"}</p>
              {message.role === "student" ? (
                <p className="ai-coach-message-text">{message.text}</p>
              ) : (
                <>
                  <p className="ai-coach-message-text">{message.reply.answer}</p>
                  {message.reply.referenced_skills?.length > 0 && (
                    <p className="ai-coach-references">Skills discussed: {message.reply.referenced_skills.join(", ")}</p>
                  )}
                  {message.reply.suggested_actions?.length > 0 && (
                    <ul className="ai-coach-actions-list">
                      {message.reply.suggested_actions.map((action, actionIndex) => <li key={`${action}-${actionIndex}`}>{action}</li>)}
                    </ul>
                  )}
                  {message.reply.learn_first && (
                    <div className="ai-coach-learn-first">
                      <p className="ai-coach-kicker">EduGraph Learn First · rank {message.reply.learn_first.rank}</p>
                      <h3>{message.reply.learn_first.skill}</h3>
                      <p>{message.reply.learn_first.reason}</p>
                      <p className="muted">
                        Gap {Math.round((message.reply.learn_first.target_proficiency - message.reply.learn_first.proficiency) * 100)} points
                        {message.reply.learn_first.prerequisites?.length > 0
                          ? ` · prerequisites: ${message.reply.learn_first.prerequisites.join(", ")}`
                          : " · no unmet prerequisites listed"}
                      </p>
                    </div>
                  )}
                </>
              )}
            </article>
          ))}
          {busy && <p className="ai-coach-loading" role="status">Checking your EduGraph context and preparing an answer…</p>}
        </div>

        {error && (
          <div className="banner error-banner ai-coach-error" role="alert">
            <span>{error}</span>
            <button type="button" className="secondary" onClick={() => sendMessage(retryMessage)} disabled={busy}>Retry</button>
          </div>
        )}

        <form className="ai-coach-compose" onSubmit={submit}>
          <label htmlFor="ai-coach-question">Your question</label>
          <textarea
            id="ai-coach-question"
            rows="3"
            maxLength="1200"
            value={draft}
            onChange={event => setDraft(event.target.value)}
            placeholder="Ask about your skills, gaps, or learning order"
            disabled={busy}
          />
          <div className="ai-coach-compose-footer">
            <span className="muted">{draft.length}/1200</span>
            <button className="primary" type="submit" disabled={busy || !draft.trim()}>
              {busy ? "Sending…" : "Send"}
            </button>
          </div>
        </form>
      </div>

      <aside className="ai-coach-sidebar">
        <h2>Suggested questions</h2>
        <div className="ai-coach-suggestions">
          {SUGGESTED_QUESTIONS.map(question => (
            <button
              className="ai-coach-suggestion"
              type="button"
              key={question}
              onClick={() => sendMessage(question)}
              disabled={busy}
            >
              {question}
            </button>
          ))}
        </div>
        <p className="ai-coach-privacy-note">The Coach receives a minimal summary of your own EduGraph data. It does not calculate scores or change your learning order.</p>
      </aside>
    </section>
  );
}