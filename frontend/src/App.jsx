import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { request } from "./services/api";
import { getMe } from "./services/authApi";
import { getCareers } from "./services/careerApi";
import { getProfile, updateProfile, uploadResume } from "./services/profileApi";
import { commitSkills, extractSkills, getSkills } from "./services/skillApi";
import { getRecommendations } from "./services/recommendationApi";
import { getSkillGraph } from "./services/graphApi";
import {
  analyzeCareerGap, getCurriculumGaps, getLearningPath, getProgress,
  getReadiness, simulateWhatIf, startProgress, updateProgress,
} from "./services/learningApi";
import Modal from "./components/common/Modal";
import TopNav, { NAV_ITEMS } from "./components/layout/TopNav";
import Footer from "./components/layout/Footer";
import LandingPage from "./components/landing/LandingPage";
import ReadinessCard from "./components/dashboard/ReadinessCard";
import SkillAreasCard from "./components/dashboard/SkillAreasCard";
import TopSkillGaps from "./components/dashboard/TopSkillGaps";
import RecentActivity from "./components/dashboard/RecentActivity";
import AiCoachBanner from "./components/dashboard/AiCoachBanner";
import DashboardShortcuts from "./components/dashboard/DashboardShortcuts";
import SkillGapCard from "./components/dashboard/SkillGapCard";
import RecommendationCard from "./components/dashboard/RecommendationCard";
import CareerCard from "./components/career/CareerCard";
import CareerRequirements from "./components/career/CareerRequirements";
import CareerSelector from "./components/career/CareerSelector";
import LearningPath from "./components/learning/LearningPath";
import ProgressTracker from "./components/learning/ProgressTracker";
import SkillCard from "./components/skills/SkillCard";
import SkillGraph from "./components/skills/SkillGraph";
import EvidenceList from "./components/skills/EvidenceList";
import WhatIfSimulator from "./components/whatif/WhatIfSimulator";
import SimulationResult from "./components/whatif/SimulationResult";
import { greeting, humanize } from "./utils/formatters";

/* Route ids used by the top nav and footer map onto the internal section names
   the data effects already key off, so no fetching logic has to move. */
const ROUTES = {
  dashboard: "Overview", skills: "Skills", careers: "Careers",
  gap: "Skill gaps", path: "Learning path", profile: "Profile",
  resume: "Resume", recommendations: "Recommendations", progress: "Progress",
  curriculum: "Curriculum", whatif: "What if",
  teacher: "Teacher dashboard", students: "Teacher students",
  admin: "Admin dashboard", adminAnalytics: "Admin analytics",
};
const NAV_FOR_SECTION = {
  Overview: "dashboard", Skills: "skills", Careers: "careers",
  "Skill gaps": "gap", "Learning path": "path",
  "Teacher dashboard": "teacher", "Teacher students": "students",
  "Admin dashboard": "admin", "Admin analytics": "adminAnalytics",
};
/* Role-scoped sections: the top nav, footer, and renderer only offer what the
   account may open. This is a UX guard, not the security boundary — every API
   request is re-authorized against the persisted role on the server, so a
   client that bypasses this list still gets 401/403/404 from the backend. */
const STUDENT_SECTIONS = ["Overview", "Skills", "Careers", "Skill gaps", "Learning path",
  "Profile", "Resume", "Recommendations", "Progress", "Curriculum", "What if"];
const SECTIONS_FOR_ROLE = {
  student: STUDENT_SECTIONS,
  teacher: ["Teacher dashboard", "Teacher students"],
  placement_admin: ["Admin dashboard", "Admin analytics"],
};
const HOME_FOR_ROLE = {
  student: "Overview", teacher: "Teacher dashboard", placement_admin: "Admin dashboard",
};
const NAV_FOR_ROLE = {
  student: NAV_ITEMS,
  teacher: [{ id: "teacher", label: "Dashboard" }, { id: "students", label: "Students" }],
  placement_admin: [{ id: "admin", label: "Dashboard" }, { id: "adminAnalytics", label: "Analytics" }],
};
const blankProfile = { university: "", degree: "", graduation_year: "", target_career_id: "" };
const bucketTone = { strong: "met", moderate: "medium", weak: "high", missing: "critical" };

/* Head copy per section so the shell labels every page the same way. */
const PAGE_HEAD = {
  Overview: ["Dashboard", "How your evidence maps to the career you are aiming for."],
  Skills: ["Skills", "Every skill below is backed by evidence you added — scores are evidence-weighted."],
  Careers: ["Career browser", "Choose a role to compare its required skills with your evidence."],
  "Skill gaps": ["Skill gap analysis", "Requirements for your target role, measured against your evidence."],
  "Learning path": ["Learning path", "A prerequisite-ordered plan — work from the top down."],
  Profile: ["Profile", "Your profile helps EduGraph match curriculum and careers."],
  Resume: ["Resume upload", "PDF and DOCX files up to 10 MB. Suggested skills are reviewed before they are saved."],
  Recommendations: ["Recommendations", "Ranked by how much of each unmet requirement a resource covers."],
  Progress: ["Progress", "Resources you have started, with the status you set."],
  Curriculum: ["Curriculum gap", "Requirements no subject in your university's curriculum covers."],
  "What if": ["What-if simulator", "Test a hypothetical improvement without changing your saved evidence."],
  "Teacher dashboard": ["Dashboard", "Your assigned classrooms and the students in them."],
  "Teacher students": ["Students", "Readiness and guidance notes for students in classrooms you own."],
  "Admin dashboard": ["Dashboard", "Institution-level view across students, teachers, and classrooms."],
  "Admin analytics": ["Placement analytics", "Career-level aggregates — never individual student records."],
};

function Bucket({ value }) {
  if (!value) return null;
  return <span className={`badge tone-${bucketTone[value] || "medium"}`}>{String(value).replaceAll("_", " ")}</span>;
}

/* The token only carries the subject and role; expose both so the shell can
   label the account without inventing a name the API never returns. */
function claims(token) {
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return { role: payload.role || "student" };
  } catch { return { role: "student" }; }
}

function Panel({ title, intro, action, children }) {
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h2>{title}</h2>
          {intro && <p className="section-intro">{intro}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

function Empty({ children = "Nothing to show yet. Add a career target and your skill evidence to get started." }) {
  return <p className="empty">{children}</p>;
}

function AuthScreen({ initialMode = "login", onBack }) {
  const { login, register } = useAuth();
  const [mode, setMode] = useState(initialMode), [email, setEmail] = useState(""), [password, setPassword] = useState(""), [name, setName] = useState("");
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const isLogin = mode === "login";
  async function submit(event) {
    event.preventDefault(); setError(""); setBusy(true);
    try { isLogin ? await login(email, password) : await register(email, password, name); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  function switchMode() { setError(""); setMode(isLogin ? "register" : "login"); }
  const form = (
    <form onSubmit={submit} className="stack">
      {!isLogin && <label>Full name<input autoComplete="name" required value={name} onChange={e => setName(e.target.value)} /></label>}
      <label>Email address<input type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} /></label>
      <label>Password<input type="password" minLength="8" autoComplete={isLogin ? "current-password" : "new-password"} required value={password} onChange={e => setPassword(e.target.value)} /></label>
      {error && <p className="error">{error}</p>}
      <button className="primary" disabled={busy}>{busy ? "Please wait…" : isLogin ? "Sign in" : "Create account"}</button>
    </form>
  );
  const switcher = (
    <p className="auth-switch">
      {isLogin ? "New to EduGraph? " : "Already registered? "}
      <button type="button" onClick={switchMode}>{isLogin ? "Create an account" : "Sign in"}</button>
      {onBack && <> · <button type="button" onClick={onBack}>Back to home</button></>}
    </p>
  );

  if (!isLogin) {
    return (
      <main className="auth-wrap">
        <section className="auth-card">
          <div className="brand-mark">EG</div>
          <p className="eyebrow">EduGraph · Skill intelligence</p>
          <h1>Create your free account</h1>
          <p className="muted">Free forever · No credit card needed. Map your evidence to career skills and build a focused learning plan.</p>
          {form}
          {switcher}
        </section>
      </main>
    );
  }

  return (
    <main className="auth-split">
      <aside className="auth-aside">
        <button type="button" className="auth-aside-brand" onClick={onBack}>
          <span className="brand-mark">EG</span>
          <span className="brand-name">EduGraph</span>
        </button>
        <div>
          <blockquote className="auth-aside-quote">
            &quot;EduGraph showed me exactly which skills I needed to land my first ML role. The gap analysis was eye-opening.&quot;
          </blockquote>
          <div className="auth-aside-person">
            <span className="avatar" aria-hidden="true">AS</span>
            <div>
              <p>Aisha Singh</p>
              <small>ML Engineer, Google · Class of &apos;24</small>
            </div>
          </div>
        </div>
        <p className="auth-aside-foot">© 2026 EduGraph</p>
      </aside>

      <div className="auth-form-pane">
        <div className="auth-form-inner">
          <h1>Welcome back</h1>
          <p className="auth-switch">Don&apos;t have an account? <button type="button" onClick={switchMode}>Sign up free</button></p>
          {form}
          <div className="auth-divider">or</div>
          {onBack && <button type="button" className="secondary" onClick={onBack}>Back to home</button>}
        </div>
      </div>
    </main>
  );
}


/* Logged-out flow: the Figma Home page is the front door; Log in / Get started /
   Create account all swap in the auth screens. Explore demo opens sign-in too,
   because every workspace call is authenticated — there is no anonymous mode. */
function LoggedOut() {
  const [view, setView] = useState(null);
  if (view) return <AuthScreen initialMode={view} onBack={() => setView(null)} />;
  const openAuth = mode => setView(mode);
  return (
    <div className="page">
      <header className="landing-header">
        <div className="landing-header-inner">
          <button type="button" className="brand" onClick={() => openAuth(null)}>
            <span className="brand-mark">EG</span>
            <span className="brand-name">EduGraph</span>
          </button>
          <div className="landing-header-actions">
            <button type="button" className="secondary" onClick={() => openAuth("login")}>Log in</button>
            <button type="button" className="primary" onClick={() => openAuth("register")}>Get started</button>
          </div>
        </div>
      </header>
      <LandingPage onAuthAction={openAuth} onExploreDemo={() => openAuth("login")} />
      <Footer onNavigate={() => openAuth("login")} />
    </div>
  );
}

function App() {
  const { token, logout } = useAuth();
  const [section, setSection] = useState("Overview"), [profile, setProfile] = useState(blankProfile), [careers, setCareers] = useState([]);
  const [readiness, setReadiness] = useState(null), [skills, setSkills] = useState([]), [gaps, setGaps] = useState([]), [path, setPath] = useState([]);
  const [resources, setResources] = useState([]), [curriculumGaps, setCurriculumGaps] = useState([]), [progress, setProgress] = useState([]);
  const [graph, setGraph] = useState({ nodes: [], edges: [] }), [careerGaps, setCareerGaps] = useState({});
  const [candidates, setCandidates] = useState([]), [uploadedDocument, setUploadedDocument] = useState(null), [file, setFile] = useState(null);
  const [requirementCareer, setRequirementCareer] = useState(null), [requirementItems, setRequirementItems] = useState([]), [requirementBusy, setRequirementBusy] = useState(false);
  const [simResult, setSimResult] = useState(null), [gapFilter, setGapFilter] = useState("all");
  const [busy, setBusy] = useState(false), [error, setError] = useState(""), [notice, setNotice] = useState("");
  const [apiState, setApiState] = useState("checking"), [, setLoaded] = useState(false);
  const [me, setMe] = useState(null);
  const [classrooms, setClassrooms] = useState([]), [adminOverview, setAdminOverview] = useState(null);
  const [adminClassrooms, setAdminClassrooms] = useState([]);
  const { role } = useMemo(() => claims(token), [token]);
  const allowedSections = useMemo(() => SECTIONS_FOR_ROLE[role] || SECTIONS_FOR_ROLE.student, [role]);
  const [form, setForm] = useState(blankProfile);
  const careerRequests = useRef(new Set());
  const setProfileValue = (key, value) => setForm(current => ({ ...current, [key]: value }));

  /* A nav/footer id outside the role's allowlist lands on that role's home —
     the backend would answer 403 for the data calls anyway. */
  const go = id => {
    const next = ROUTES[id] || id;
    setSection(allowedSections.includes(next) ? next : (HOME_FOR_ROLE[role] || "Overview"));
    setError(""); setNotice("");
  };
  useEffect(() => {
    if (token && !allowedSections.includes(section)) setSection(HOME_FOR_ROLE[role] || "Overview");
  }, [token, role, section, allowedSections]);

  useEffect(() => {
    if (!token) return;
    let active = true;
    getCareers().then(c => { if (active) { setCareers(c); setApiState("online"); } }).catch(e => { if (active) { setError(e.message); setApiState("offline"); setLoaded(true); } });
    getMe().then(m => { if (active) setMe(m); }).catch(() => { if (active) setMe(null); });
    if (role === "student") getProfile().then(p => {
      if (!active) return;
      setProfile(p); setForm({ university: p.university || "", degree: p.degree || "", graduation_year: p.graduation_year || "", target_career_id: p.target_career_id || "" });
    }).catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [token, role]);

  /* Staff data loads stay role-scoped so a teacher/admin sign-in never calls the
     student endpoints that would answer 403. */
  const loadStaffData = useCallback(() => {
    if (role === "teacher") {
      return request("/teacher/classrooms").then(rows => { setClassrooms(rows); setApiState("online"); });
    }
    if (role === "placement_admin") {
      return Promise.all([request("/admin/analytics/overview"), request("/admin/analytics/classrooms")])
        .then(([overview, rooms]) => { setAdminOverview(overview); setAdminClassrooms(rooms); setApiState("online"); });
    }
    return Promise.resolve();
  }, [role]);
  useEffect(() => {
    if (!token || role === "student") return;
    loadStaffData().catch(e => { setError(e.message); setApiState("offline"); });
  }, [token, role, loadStaffData]);

  const refresh = useCallback(async () => {
    setBusy(true); setError(""); setApiState("checking");
    if (role !== "student") {
      try { await loadStaffData(); } catch (e) { setError(e.message); setApiState("offline"); }
      setBusy(false); return;
    }
    const results = await Promise.allSettled([getReadiness(), getSkills(), getRecommendations(), getProgress()]);
    if (results[0].status === "fulfilled") setReadiness(results[0].value);
    if (results[1].status === "fulfilled") setSkills(results[1].value);
    if (results[2].status === "fulfilled") setResources(results[2].value);
    if (results[3].status === "fulfilled") setProgress(results[3].value);
    const rejected = results.find(result => result.status === "rejected");
    if (rejected) setError(rejected.reason.message);
    setApiState(results.some(result => result.status === "fulfilled") ? "online" : "offline");
    setLoaded(true);
    setBusy(false);
  }, [role, loadStaffData]);
  useEffect(() => { if (token && role === "student") refresh(); }, [token, role, refresh]);
  useEffect(() => {
    if (role !== "student" || !token) return;
    getSkillGraph().then(setGraph).catch(() => setGraph({ nodes: [], edges: [] }));
  }, [token, role]);

  useEffect(() => {
    if (role !== "student" || !token || section !== "Skill gaps" || !profile?.target_career_id) return;
    analyzeCareerGap(profile.target_career_id).then(result => setGaps(result.items || [])).catch(e => setError(e.message));
  }, [token, section, role, profile?.target_career_id]);

  useEffect(() => {
    if (role === "student" && token && section === "Learning path") getLearningPath().then(result => setPath(result.steps || [])).catch(e => setError(e.message));
    if (role === "student" && token && section === "Curriculum") getCurriculumGaps().then(result => setCurriculumGaps(result.gaps || [])).catch(e => setError(e.message));
  }, [token, section, role]);

  useEffect(() => { if (role === "student" && token && section === "Recommendations") getRecommendations().then(setResources).catch(e => setError(e.message)); }, [token, section, role]);

  /* The career browser scores each card against its real requirement list. That
     is one gap-analysis request per career; a ponytail: N+1 ceiling — the
     catalogue is small and results are cached, so it stays cheap. Upgrade path
     is a batch readiness endpoint if the catalogue grows. */
  useEffect(() => {
    if (role !== "student" || !token || section !== "Careers" || !careers.length) return;
    const missing = careers.filter(career => !careerRequests.current.has(career.id));
    if (!missing.length) return;
    missing.forEach(career => careerRequests.current.add(career.id));
    let active = true;
    Promise.allSettled(missing.map(career => analyzeCareerGap(career.id))).then(results => {
      if (!active) return;
      const next = {};
      results.forEach((result, index) => { if (result.status === "fulfilled") next[missing[index].id] = result.value.items || []; });
      if (Object.keys(next).length) setCareerGaps(current => ({ ...current, ...next }));
    });
    return () => { active = false; };
  }, [token, role, section, careers]);

  async function saveProfile(event) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const saved = await updateProfile({ ...form, graduation_year: form.graduation_year ? Number(form.graduation_year) : null, target_career_id: form.target_career_id ? Number(form.target_career_id) : null });
      setProfile(saved); setNotice("Profile saved.");
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function chooseCareer(id) {
    try {
      const saved = await updateProfile({ target_career_id: id });
      setProfile(saved); setForm(current => ({ ...current, target_career_id: id })); setNotice("Career target updated.");
    } catch (e) { setError(e.message); }
  }
  async function openRequirements(careerId) {
    setRequirementCareer(careers.find(c => c.id === careerId) || null);
    setRequirementItems(careerGaps[careerId] || []); setRequirementBusy(true); setError("");
    try {
      const result = await analyzeCareerGap(careerId);
      setRequirementItems(result.items || []);
      setCareerGaps(current => ({ ...current, [careerId]: result.items || [] }));
    } catch (e) { setError(e.message); } finally { setRequirementBusy(false); }
  }
  async function uploadAndExtract(event) {
    event.preventDefault(); if (!file) return;
    setBusy(true); setError(""); setCandidates([]); setNotice("");
    try {
      const result = await uploadResume(file);
      setUploadedDocument(result.id);
      const found = await extractSkills({ document_id: result.id });
      setCandidates(found);
      setNotice(`Resume processed. Review ${found.length} suggested skills before adding them.`);
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function commitCandidates() {
    setBusy(true); setError("");
    try {
      await commitSkills(uploadedDocument, candidates.filter(row => row.selected !== false).map(({ selected, ...row }) => row));
      setCandidates([]); setNotice("Selected skills added to your evidence."); await refresh();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function startLearning(resourceId) {
    try { await startProgress(resourceId); setProgress(await getProgress()); setNotice("Resource added to your learning progress."); setSection("Progress"); }
    catch (e) { setError(e.message); }
  }
  async function completeProgress(id, status) {
    try { await updateProgress(id, status); setProgress(await getProgress()); }
    catch (e) { setError(e.message); }
  }
  async function runWhatIf(skillId, proficiency) {
    setBusy(true); setError("");
    try { setSimResult(await simulateWhatIf({ [skillId]: proficiency })); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  const isStudent = role === "student";
  const targetCareer = careers.find(career => career.id === Number(profile?.target_career_id)) || null;
  const proficiencyById = useMemo(() => Object.fromEntries(skills.map(skill => [skill.skill_id, skill.proficiency])), [skills]);
  /* prefer the on-demand gap analysis, but fall back to the readiness payload
     that always loads on sign-in so the dashboard works before a visit to the
     Skill Gap page. */
  const gapItems = gaps.length ? gaps : (readiness?.gaps || []);
  const openGaps = gapItems.filter(gap => gap.bucket !== "strong");
  const metGaps = gapItems.filter(gap => gap.bucket === "strong");
  const filteredGaps = gapFilter === "met" ? metGaps : gapFilter === "open" ? openGaps : gapItems;
  const activity = useMemo(() => progress
    .filter(row => row.updated_at || row.created_at)
    .map(row => ({ id: row.id, at: row.updated_at || row.created_at, status: row.status, title: resources.find(resource => resource.id === row.resource_id)?.title || `Resource #${row.resource_id ?? "custom"}` }))
    .sort((a, b) => new Date(b.at) - new Date(a.at)).slice(0, 6), [progress, resources]);

  if (!token) return <LoggedOut />;

  const [heading, headingCopy] = PAGE_HEAD[section] || [section, ""];
  const gapsRoute = profile?.target_career_id ? "gap" : "careers";

  return (
    <div className="page">
      <TopNav
        active={NAV_FOR_SECTION[section] || ""}
        items={NAV_FOR_ROLE[role] || NAV_FOR_ROLE.student}
        onNavigate={go}
        user={{ name: me?.full_name || (isStudent ? "Student account" : humanize(role)) }}
        onSignOut={logout}
      />
      <main className="page-body">
        <div className="page-head">
          <div>
            <p className="eyebrow">{greeting()} · {humanize(role)} workspace</p>
            <h1>{heading}</h1>
            {headingCopy && <p>{headingCopy}</p>}
          </div>
          <div className="top-actions">
            <span className={`status-pill${apiState === "online" ? "" : apiState === "offline" ? " is-offline" : " is-checking"}`} role="status">
              <i aria-hidden="true" />
              {apiState === "online" ? "API connected" : apiState === "offline" ? "API offline" : "Checking API…"}
            </span>
            <button className="secondary" onClick={refresh} disabled={busy}>{busy ? "Updating…" : "Refresh"}</button>
          </div>
        </div>

        {error && <div className="banner error-banner" role="alert">{error}<button type="button" onClick={() => setError("")} aria-label="Dismiss error">×</button></div>}
        {notice && <div className="banner success-banner" role="status">{notice}<button type="button" onClick={() => setNotice("")} aria-label="Dismiss message">×</button></div>}

        {isStudent && section === "Overview" && (
          <>
            <div className="dashboard-greeting-header">
              <div className="greeting-text-wrap">
                <h1>{greeting()}{targetCareer ? `, ${targetCareer.name}` : ""}</h1>
                <p>Here&apos;s your skill snapshot for today.</p>
              </div>
              <div className="dashboard-header-actions">
                <button type="button" className="secondary" onClick={() => go("resume")}>Update résumé</button>
                <button type="button" className="primary" onClick={() => go("path")}>My learning path</button>
              </div>
            </div>

            <div className="dashboard-top-row">
              <ReadinessCard readiness={readiness} careerName={targetCareer?.name} skills={skills} progress={progress} />
              <SkillAreasCard skills={skills} onViewAll={() => go("skills")} />
            </div>

            <div className="dashboard-middle-row">
              <TopSkillGaps
                gaps={openGaps}
                onFullAnalysis={() => go(gapsRoute)}
                onAction={() => go("recommendations")}
              />
              <RecentActivity activity={activity} />
            </div>

            <AiCoachBanner
              skillCount={skills.length}
              gapCount={openGaps.length}
              topGap={openGaps[0]?.skill_name}
              careerName={targetCareer?.name}
              onSimulate={() => go("whatif")}
              onAskCoach={() => go("recommendations")}
            />

            <DashboardShortcuts onNavigate={go} />
          </>
        )}

        {isStudent && section === "Profile" && (
          <Panel title="Profile details">
            <p className="muted">Your profile helps EduGraph match curriculum and careers.</p>
            <form className="form-grid" onSubmit={saveProfile}>
              <label>University<input value={form.university} onChange={e => setProfileValue("university", e.target.value)} maxLength="255" /></label>
              <label>Degree<input value={form.degree} onChange={e => setProfileValue("degree", e.target.value)} maxLength="255" /></label>
              <label>Graduation year<input type="number" min="1950" max="2100" value={form.graduation_year} onChange={e => setProfileValue("graduation_year", e.target.value)} /></label>
              <label>Target career<select value={form.target_career_id} onChange={e => setProfileValue("target_career_id", e.target.value)}><option value="">Select a career</option>{careers.map(career => <option key={career.id} value={career.id}>{career.name}</option>)}</select></label>
              <div className="form-actions"><button className="primary" disabled={busy}>Save profile</button><span>{profile?.profile_completion_pct ?? 0}% complete</span></div>
            </form>
          </Panel>
        )}

        {isStudent && section === "Careers" && (
          <>
            <div className="goal-row">
              <CareerSelector careers={careers} value={profile?.target_career_id} onChange={chooseCareer} />
              {targetCareer && <p className="muted">Scoring every role against your current evidence.</p>}
            </div>
            <div className="career-grid">
              {careers.map(career => (
                <CareerCard
                  key={career.id}
                  career={career}
                  selected={Number(profile?.target_career_id) === career.id}
                  requirements={careerGaps[career.id] ?? null}
                  onSelect={chooseCareer}
                  onViewRequirements={openRequirements}
                />
              ))}
            </div>
            {!careers.length && <Empty>Career catalogue is empty. Run the backend data seed script first.</Empty>}
          </>
        )}

        {isStudent && section === "Skills" && (
          <>
            <div className="query-row">
              <p className="muted">{skills.length} evidenced skill{skills.length === 1 ? "" : "s"} · {metGaps.length} requirements met for {targetCareer?.name || "your target role"}.</p>
              <button className="secondary" onClick={() => go("resume")}>Add resume evidence</button>
            </div>
            <SkillGraph nodes={graph.nodes} edges={graph.edges} proficiencyById={proficiencyById} />
            <Panel title="Skills supported by your evidence" intro="Scores are evidence-weighted, so a certification carries more than a single line on a resume.">
              {skills.length
                ? <div className="skill-grid">{skills.map(skill => <SkillCard key={skill.skill_id} skill={skill} />)}</div>
                : <Empty>No skill evidence yet. Upload a resume or add a project to get measured.</Empty>}
            </Panel>
          </>
        )}

        {isStudent && section === "Resume" && (
          <>
            <Panel title="Upload a resume">
              <p className="muted">PDF and DOCX files up to 10 MB. Suggested skills are reviewed before they are saved.</p>
              <form className="upload-form" onSubmit={uploadAndExtract}>
                <input type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={e => setFile(e.target.files?.[0] || null)} required />
                <button className="primary" disabled={busy || !file}>{busy ? "Processing…" : "Upload and find skills"}</button>
              </form>
            </Panel>
            <Panel title="Evidence on file" intro="Everything currently measured against your career target.">
              <EvidenceList items={skills} onAddEvidence={() => go("resume")} />
            </Panel>
            {candidates.length > 0 && (
              <Modal open title="Review extracted skills" onClose={() => setCandidates([])}>
                <p className="muted">Uncheck anything that is not genuinely evidenced — nothing is saved until you confirm.</p>
                <div className="candidate-list">
                  {candidates.map(candidate => (
                    <label key={candidate.skill_id} className="candidate">
                      <input type="checkbox" checked={candidate.selected !== false} onChange={e => setCandidates(rows => rows.map(row => row.skill_id === candidate.skill_id ? { ...row, selected: e.target.checked } : row))} />
                      <span><b>{candidate.skill_name}</b><small>Matched “{candidate.matched_text}” · {candidate.match_type}</small></span>
                      <strong>{Math.round(candidate.confidence * 100)}%</strong>
                    </label>
                  ))}
                </div>
                <div className="form-actions">
                  <button className="primary" onClick={commitCandidates} disabled={busy}>{busy ? "Saving…" : `Add ${candidates.filter(row => row.selected !== false).length} skills to my evidence`}</button>
                  <button className="secondary" onClick={() => setCandidates([])}>Discard</button>
                </div>
              </Modal>
            )}
          </>
        )}

        {isStudent && section === "Skill gaps" && (
          <>
            <div className="stat-grid">
              <article className="stat-card tone-critical"><span>Critical gaps</span><strong>{openGaps.filter(gap => gap.bucket === "missing").length}</strong><p>No evidence yet</p></article>
              <article className="stat-card tone-high"><span>High priority</span><strong>{openGaps.filter(gap => gap.bucket === "weak").length}</strong><p>Below the expected level</p></article>
              <article className="stat-card tone-medium"><span>Medium priority</span><strong>{openGaps.filter(gap => gap.bucket === "moderate").length}</strong><p>Close to the bar</p></article>
              <article className="stat-card tone-met"><span>Skills met</span><strong>{metGaps.length}</strong><p>Requirements satisfied</p></article>
            </div>
            <Panel
            title={targetCareer?.name ? `${targetCareer.name} · requirements` : "Career skill gaps"}
            intro={targetCareer ? "Missing means no evidence yet; weak means evidence sits below the expected level." : "Choose a career target to measure requirements against your evidence."}
            action={
              <div className="filter-row">
                {[["all", "All"], ["open", "Gaps only"], ["met", "Met"]].map(([value, label]) => (
                  <button key={value} type="button" className={gapFilter === value ? "chip is-active" : "chip"} aria-pressed={gapFilter === value} onClick={() => setGapFilter(value)}>{label}</button>
                ))}
              </div>
            }
          >
            {filteredGaps.length
              ? <div className="stack-gap">{filteredGaps.map(gap => (
                  <SkillGapCard key={gap.skill_id} gap={gap} actionLabel="See resources →" onAction={() => go("recommendations")} />
                ))}</div>
              : <Empty>{targetCareer ? "Nothing matches this filter." : "Choose a career target to measure requirements against your evidence."}</Empty>}
            </Panel>
          </>
        )}

        {isStudent && section === "Learning path" && (
          <>
            <LearningPath
              steps={path}
              onRefresh={() => getLearningPath().then(result => setPath(result.steps || [])).catch(e => setError(e.message))}
            />
            <Panel title="Progress tracker" intro="Resources you have started, with the status you set.">
              <ProgressTracker progress={progress} resources={resources} onStatusChange={completeProgress} />
            </Panel>
          </>
        )}

        {isStudent && section === "Recommendations" && (
          <Panel title="Learning resources matched to your gaps" intro="Ranked by how much of each unmet requirement a resource covers, weighted by importance.">
            {resources.length
              ? resources.map(resource => <RecommendationCard key={resource.id} resource={resource} onStart={startLearning} />)
              : <Empty>Nothing recommended yet. Choose a career and add skill evidence first.</Empty>}
          </Panel>
        )}

        {isStudent && section === "Progress" && (
          <Panel title="My learning progress" intro="Resources you have started. Update the status as you go.">
            <ProgressTracker progress={progress} resources={resources} onStatusChange={completeProgress} />
          </Panel>
        )}

        {isStudent && section === "Curriculum" && (
          <Panel title="Skills not covered by your curriculum" intro="Requirements for your target role that no subject in your university's curriculum covers.">
            <GapList items={curriculumGaps} />
            {!curriculumGaps.length && <Empty>Choose a university and target career to check curriculum coverage.</Empty>}
          </Panel>
        )}

        {isStudent && section === "What if" && (
          <>
            <Panel title="Try a hypothetical skill improvement">
              <WhatIfSimulator gaps={openGaps} busy={busy} onSimulate={runWhatIf} />
            </Panel>
            <SimulationResult result={simResult} onReset={() => setSimResult(null)} />
          </>
        )}

        {role === "teacher" && section === "Teacher dashboard" && (
          <>
            <div className="dashboard-greeting-header">
              <div className="greeting-text-wrap">
                <h1>{greeting()}</h1>
                <p>Your assigned classrooms and the students in them.</p>
              </div>
              <div className="dashboard-header-actions">
                <button type="button" className="primary" onClick={() => go("students")}>View students</button>
              </div>
            </div>

            <div className="stat-grid">
              <article className="stat-card"><span>Classrooms</span><strong>{classrooms.length}</strong></article>
              <article className="stat-card"><span>Students</span><strong>{classrooms.reduce((total, room) => total + room.student_count, 0)}</strong></article>
            </div>

            <Panel title="My classrooms" intro="Only classrooms assigned to you appear here.">
              {classrooms.length ? (
                <div className="list">
                  {classrooms.map(room => (
                    <div className="list-row" key={room.classroom_id}>
                      <b>{room.name}</b>
                      <span>{room.student_count} student{room.student_count === 1 ? "" : "s"}</span>
                      <button className="secondary" onClick={() => go("students")}>View</button>
                    </div>
                  ))}
                </div>
              ) : <Empty>No classrooms are assigned to you yet. An operator links classrooms to your account.</Empty>}
            </Panel>
          </>
        )}

        {role === "teacher" && section === "Teacher students" && (
          <Panel title="Students in your classrooms" intro="Readiness and top gaps come from each student's own evidence; your notes stay between you and the student.">
            <TeacherStudents />
          </Panel>
        )}

        {role === "placement_admin" && section === "Admin dashboard" && (
          <>
            <div className="dashboard-greeting-header">
              <div className="greeting-text-wrap">
                <h1>{greeting()}</h1>
                <p>Institution-level view across students, teachers, and classrooms.</p>
              </div>
            </div>

            <div className="stat-grid">
              <article className="stat-card"><span>Students</span><strong>{adminOverview?.total_students ?? 0}</strong></article>
              <article className="stat-card"><span>Teachers</span><strong>{adminOverview?.total_teachers ?? 0}</strong></article>
              <article className="stat-card"><span>Classrooms</span><strong>{adminOverview?.total_classrooms ?? 0}</strong></article>
              <article className="stat-card"><span>Career fields</span><strong>{adminOverview?.career_distribution?.length ?? 0}</strong></article>
            </div>

            <Panel title="Classrooms" intro="Class sizes only — student and teacher names stay with the people who work with them.">
              {adminClassrooms.length ? (
                <div className="list">
                  {adminClassrooms.map(room => (
                    <div className="list-row" key={room.classroom_id}>
                      <b>{room.name}</b>
                      <span>{room.student_count} student{room.student_count === 1 ? "" : "s"}</span>
                    </div>
                  ))}
                </div>
              ) : <Empty>No classrooms exist yet.</Empty>}
            </Panel>
          </>
        )}

        {role === "placement_admin" && section === "Admin analytics" && (
          <Panel title="Career readiness analytics" intro="Aggregate, career-level figures — never individual student records.">
            <AdminAnalytics />
          </Panel>
        )}
      </main>
      <Footer onNavigate={go} allowLink={to => allowedSections.includes(ROUTES[to])} />
      {requirementCareer && (
        <Modal open title={`${requirementCareer.name} requirements`} onClose={() => setRequirementCareer(null)}>
          <CareerRequirements career={requirementCareer} items={requirementItems} loading={requirementBusy} error={error} onClose={() => setRequirementCareer(null)} />
        </Modal>
      )}
    </div>
  );
}

function GapList({ items }) {
  if (!items?.length) return <Empty />;
  return (
    <div className="list">
      {items.map(item => (
        <div className="list-row" key={item.skill_id}>
          <div><b>{item.skill_name}</b><small>{item.reason || `importance ${item.importance}`}</small></div>
          <Bucket value={item.bucket} />
          <div className="gap-values">
            <span>Current {Math.round((item.proficiency || 0) * 100)}%</span>
            <span>Target {Math.round((item.target_proficiency || 0) * 100)}%</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function TeacherStudents() {
  const [rows, setRows] = useState([]), [selected, setSelected] = useState(null), [note, setNote] = useState(""), [error, setError] = useState(""), [notice, setNotice] = useState("");
  useEffect(() => { request("/teacher/students").then(setRows).catch(e => setError(e.message)); }, []);
  async function openStudent(id) {
    setError("");
    try { setSelected(await request(`/teacher/students/${id}`)); }
    catch (e) { setError(e.message); }
  }
  async function addNote(event) {
    event.preventDefault();
    try { await request(`/teacher/students/${selected.student_id}/notes`, { method: "POST", body: JSON.stringify({ note }) }); setNote(""); setNotice("Note saved."); }
    catch (e) { setError(e.message); }
  }
  return (
    <>
      {error && <p className="error">{error}</p>}
      {notice && <p className="success-text">{notice}</p>}
      <div className="list">
        {rows.map(row => (
          <div className="list-row" key={row.student_id}>
            <b>{row.full_name}</b>
            <span>{row.readiness}% ready</span>
            <span>{row.top_gaps.length} top gaps</span>
            <button className="secondary" onClick={() => openStudent(row.student_id)}>View</button>
          </div>
        ))}
        {!rows.length && <Empty>No students are assigned to your classroom yet.</Empty>}
      </div>
      {selected && (
        <div className="teacher-detail">
          <h3>{selected.full_name} · {selected.readiness.score}% readiness</h3>
          <GapList items={selected.gaps} />
          <form className="inline-form" onSubmit={addNote}>
            <label>Guidance note<input value={note} onChange={e => setNote(e.target.value)} maxLength="10000" required /></label>
            <button className="primary">Save note</button>
          </form>
        </div>
      )}
    </>
  );
}

function AdminAnalytics() {
  const [rows, setRows] = useState([]), [overview, setOverview] = useState(null), [error, setError] = useState("");
  useEffect(() => {
    Promise.all([request("/admin/analytics/careers"), request("/admin/analytics/overview")])
      .then(([careers, totals]) => { setRows(careers); setOverview(totals); })
      .catch(e => setError(e.message));
  }, []);
  if (error) return <p className="error">{error}</p>;
  return (
    <>
      <p className="muted">{overview?.total_students ?? 0} student profiles across {overview?.career_distribution?.length ?? 0} career groups.</p>
      <div className="career-grid">
        {rows.map(row => (
          <article className="career-card" key={row.career_id}>
            <h3>{row.career_name}</h3>
            <p>{row.target_student_count} target students · {row.average_readiness}% average readiness</p>
            <small>Common gaps: {row.common_missing_skills.map(skill => skill.skill_name).join(", ") || "none"}</small>
          </article>
        ))}
      </div>
    </>
  );
}

export default function RootApp() {
  return <AuthProvider><App /></AuthProvider>;
}






