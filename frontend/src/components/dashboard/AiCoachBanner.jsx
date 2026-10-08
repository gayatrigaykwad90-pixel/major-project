export default function AiCoachBanner({ onSimulate, onAskCoach }) {
  return (
    <section className="ai-coach-banner">
      <div className="ai-coach-left">
        <div className="ai-coach-icon-badge">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <rect x="3" y="11" width="18" height="10" rx="2" />
            <circle cx="12" cy="5" r="2" />
            <path d="M12 7v4" />
            <line x1="8" y1="16" x2="8" y2="16" />
            <line x1="16" y1="16" x2="16" y2="16" />
          </svg>
        </div>
        <div className="ai-coach-text-wrap">
          <h4 className="ai-coach-title">EduGraph AI Coach</h4>
          <p className="ai-coach-body">Ask about your recorded skills, career gaps, evidence, or what to learn next.</p>
        </div>
      </div>

      <div className="ai-coach-actions">
        <button
          type="button"
          className="btn-ai-simulate"
          onClick={onSimulate}
        >
          Simulate
        </button>
        <button
          type="button"
          className="btn-ai-coach"
          onClick={onAskCoach}
        >
          Ask coach
        </button>
      </div>
    </section>
  );
}
