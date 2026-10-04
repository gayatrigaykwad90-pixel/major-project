import Gauge from "../common/Gauge";

const UNIVERSITIES = ["MIT", "Stanford", "CMU", "ETH Zürich", "UCL", "TU Berlin", "NUS"];

const EVIDENCE_SOURCES = [
  { icon: "📄", label: "Resume / CV" },
  { icon: "🎓", label: "Transcripts" },
  { icon: "🐙", label: "GitHub repos" },
  { icon: "📜", label: "Certificates" },
  { icon: "🏆", label: "Competitions" },
  { icon: "💼", label: "Work history" },
];

const RECOMMENDED_COURSES = [
  {
    title: "MLOps with Docker & Kubernetes",
    provider: "Coursera",
    duration: "6 weeks",
    tag: "High impact",
    tagTone: "good",
  },
  {
    title: "System Design Fundamentals",
    provider: "Educative",
    duration: "4 weeks",
    tag: "Urgent",
    tagTone: "critical",
  },
  {
    title: "Applied Statistics for ML",
    provider: "Khan Academy",
    duration: "3 weeks",
    tag: "Quick win",
    tagTone: "medium",
  },
];

const HOW_IT_WORKS = [
  {
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="10" />
        <polyline points="12 6 12 12 16 14" />
      </svg>
    ),
    title: "Evidence → Skills",
    description: "Upload coursework, projects, and certifications. EduGraph automatically tags and maps them to a structured skill ontology.",
  },
  {
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
        <polyline points="14 2 14 8 20 8" />
        <line x1="16" y1="13" x2="8" y2="13" />
        <line x1="16" y1="17" x2="8" y2="17" />
        <polyline points="10 9 9 9 8 9" />
      </svg>
    ),
    title: "Career Gap Analysis",
    description: "See exactly which skills you need for your target role — and how far away you are from each requirement, at a glance.",
  },
  {
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <line x1="18" y1="20" x2="18" y2="10" />
        <line x1="12" y1="20" x2="12" y2="4" />
        <line x1="6" y1="20" x2="6" y2="14" />
      </svg>
    ),
    title: "Personalized Path",
    description: "Get a prioritized learning path that closes your gaps faster — with real courses, not generic advice.",
  },
];

export default function LandingPage({ onExploreDemo, onAuthAction }) {
  return (
    <div className="landing-page">
      {/* 1. Hero Section (PDF Page 1) */}
      <section className="landing-hero-section">
        <div className="landing-hero-content">
          <div className="landing-hero-badge">
            <span className="badge-check">✓</span>
            <span className="badge-highlight">Always free</span>
            <span className="badge-divider">·</span>
            <span>No account needed to explore</span>
          </div>

          <h1 className="landing-hero-title">
            Turn your learning into a career-ready skill graph
          </h1>

          <p className="landing-hero-subtitle">
            EduGraph maps your coursework, projects, and certifications to a structured skill ontology — then shows you exactly what gaps stand between you and your target role.
          </p>

          <div className="landing-hero-actions">
            <button
              type="button"
              className="primary btn-hero-primary"
              onClick={() => onAuthAction("register")}
            >
              Create account
            </button>
            <button
              type="button"
              className="secondary btn-hero-secondary"
              onClick={onExploreDemo}
            >
              Explore demo
            </button>
          </div>

          <div className="landing-hero-trust">
            <span><span className="trust-check">✓</span> No credit card</span>
            <span><span className="trust-check">✓</span> No subscription</span>
            <span><span className="trust-check">✓</span> Open to everyone</span>
          </div>
        </div>

        {/* Hero Floating Card Preview (PDF Page 1) */}
        <div className="landing-hero-preview">
          <div className="hero-readiness-card">
            <div className="hero-card-header">
              <span className="hero-card-badge">• +12 skills this week</span>
            </div>

            <div className="hero-card-main">
              <div className="hero-gauge-wrap">
                <Gauge value={72} size={88} stroke={8} tone="good">
                  <div className="gauge-score-wrap">
                    <span className="gauge-score-value">72</span>
                    <span className="gauge-score-denom">/100</span>
                  </div>
                </Gauge>
              </div>

              <div className="hero-card-info">
                <h3>Career Readiness</h3>
                <p className="hero-target-role">
                  ML Engineer <span className="hero-at-company">@ Google</span>
                </p>
                <span className="badge tone-warn hero-gaps-badge">4 gaps to close</span>
              </div>
            </div>

            <div className="hero-skill-bars">
              <div className="hero-skill-row">
                <div className="hero-skill-meta">
                  <span className="hero-skill-name">Python</span>
                  <span className="hero-skill-pct">90%</span>
                </div>
                <div className="meter tone-good"><i style={{ width: "90%" }} /></div>
              </div>

              <div className="hero-skill-row">
                <div className="hero-skill-meta">
                  <span className="hero-skill-name">Machine Learning</span>
                  <span className="hero-skill-pct">65%</span>
                </div>
                <div className="meter tone-good"><i style={{ width: "65%" }} /></div>
              </div>

              <div className="hero-skill-row">
                <div className="hero-skill-meta">
                  <span className="hero-skill-name">MLOps / Deployment</span>
                  <span className="hero-skill-pct">28%</span>
                </div>
                <div className="meter tone-low"><i style={{ width: "28%" }} /></div>
              </div>

              <div className="hero-skill-row">
                <div className="hero-skill-meta">
                  <span className="hero-skill-name">System Design</span>
                  <span className="hero-skill-pct">45%</span>
                </div>
                <div className="meter tone-warn"><i style={{ width: "45%" }} /></div>
              </div>
            </div>

            <div className="hero-card-footer">
              <span className="hero-delta">↑ 8 pts from last month</span>
            </div>
          </div>
        </div>
      </section>

      {/* 2. University Ribbon & Dark Navy Stats Banner (PDF Page 2) */}
      <section className="landing-partner-ribbon">
        <div className="partner-ribbon-inner">
          {UNIVERSITIES.map((name) => (
            <span key={name} className="partner-logo">{name}</span>
          ))}
        </div>
      </section>

      <section className="landing-navy-stats">
        <div className="navy-stats-inner">
          <div className="navy-stat-item">
            <strong>14,200+</strong>
            <span>Students mapped</span>
          </div>
          <div className="navy-stat-item">
            <strong>320</strong>
            <span>Skills tracked</span>
          </div>
          <div className="navy-stat-item">
            <strong>89</strong>
            <span>Career pathways</span>
          </div>
          <div className="navy-stat-item">
            <strong>4.8/5</strong>
            <span>Student satisfaction</span>
          </div>
        </div>
      </section>

      {/* 3. Evidence Engine Section (PDF Page 2) */}
      <section className="landing-section landing-evidence-section">
        <div className="section-centered-header">
          <span className="eyebrow">Evidence Engine</span>
          <h2>We read your evidence — you don&apos;t fill out forms</h2>
          <p className="section-subtitle">
            Connect GitHub, upload a transcript, drop in a certificate. EduGraph parses every source and maps it to your skill graph automatically.
          </p>
        </div>

        <div className="evidence-pill-grid">
          {EVIDENCE_SOURCES.map((source) => (
            <div key={source.label} className="evidence-pill">
              <span className="evidence-pill-icon">{source.icon}</span>
              <span className="evidence-pill-label">{source.label}</span>
            </div>
          ))}
        </div>
      </section>

      {/* 4. The Process Section (PDF Page 3) */}
      <section className="landing-section landing-process-section">
        <div className="process-grid">
          <div className="process-left">
            <span className="eyebrow">The Process</span>
            <h2>Three steps to career clarity</h2>

            <div className="process-steps">
              <div className="process-step-item">
                <span className="process-step-num">01</span>
                <div className="process-step-body">
                  <h3>Upload your evidence</h3>
                  <p>Drag in a PDF résumé, transcript, or project portfolio. We parse and extract skill signals automatically.</p>
                </div>
              </div>

              <div className="process-step-item">
                <span className="process-step-num">02</span>
                <div className="process-step-body">
                  <h3>Pick your target career</h3>
                  <p>Browse 89 career profiles — from ML Engineer to UX Lead — each with a vetted skill requirement map.</p>
                </div>
              </div>

              <div className="process-step-item">
                <span className="process-step-num">03</span>
                <div className="process-step-body">
                  <h3>Follow your learning path</h3>
                  <p>Get a step-by-step roadmap of exactly what to learn, in what order, to close each gap efficiently.</p>
                </div>
              </div>
            </div>
          </div>

          <div className="process-right">
            <div className="recommended-card">
              <div className="recommended-header">
                <span className="eyebrow">Recommended for you</span>
              </div>
              <div className="recommended-list">
                {RECOMMENDED_COURSES.map((course) => (
                  <div key={course.title} className="recommended-item">
                    <div className="recommended-item-info">
                      <h4>{course.title}</h4>
                      <p>{course.provider} · {course.duration}</p>
                    </div>
                    <span className={`badge tone-${course.tagTone}`}>{course.tag}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 5. How It Works Section (PDF Page 4) */}
      <section className="landing-section landing-how-section">
        <div className="section-centered-header">
          <span className="eyebrow">How it works</span>
          <h2>From scattered evidence to clear direction</h2>
        </div>

        <div className="how-cards-grid">
          {HOW_IT_WORKS.map((item) => (
            <div key={item.title} className="how-card">
              <div className="how-card-icon">{item.icon}</div>
              <h3>{item.title}</h3>
              <p>{item.description}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 6. Free For Every Student CTA Banner (PDF Page 5) */}
      <section className="landing-cta-banner">
        <div className="landing-cta-inner">
          <h2>Free for every student, forever.</h2>
          <p>
            No pricing tiers, no freemium limits. EduGraph is a free tool — join 14,200+ students who&apos;ve used it to find a clear path to their career goals.
          </p>
          <div className="landing-cta-actions">
            <button
              type="button"
              className="btn-cta-primary"
              onClick={() => onAuthAction("register")}
            >
              Create free account
            </button>
            <button
              type="button"
              className="btn-cta-secondary"
              onClick={onExploreDemo}
            >
              Explore without signing up
            </button>
          </div>
          <div className="landing-cta-footnote">
            <span>No credit card</span>
            <span className="footnote-dot">·</span>
            <span>No subscription</span>
            <span className="footnote-dot">·</span>
            <span>No hidden limits</span>
          </div>
        </div>
      </section>
    </div>
  );
}
