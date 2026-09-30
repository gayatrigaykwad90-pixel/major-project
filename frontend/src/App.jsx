import { useEffect, useMemo, useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { getCareers } from "./services/careerApi";
import { request } from "./services/api";
import { getProfile, updateProfile, uploadResume } from "./services/profileApi";
import { commitSkills, extractSkills, getSkills } from "./services/skillApi";
import { getRecommendations } from "./services/recommendationApi";
import Modal from "./components/common/Modal";
import { analyzeCareerGap, getCurriculumGaps, getLearningPath, getProgress, getReadiness, simulateWhatIf, startProgress, updateProgress } from "./services/learningApi";

const navGroups = [
  { label: "Plan", items: ["Overview", "Profile", "Careers"] },
  { label: "Build", items: ["Skills", "Resume", "Skill gaps"] },
  { label: "Track", items: ["Learning path", "Recommendations", "Progress"] },
  { label: "Review", items: ["Curriculum", "What if"] },
];
const sections = navGroups.flatMap(group => group.items);
const blankProfile = { university: "", degree: "", graduation_year: "", target_career_id: "" };
const bucketTone = { strong: "is-strong", moderate: "is-moderate", weak: "is-weak", missing: "is-missing" };
function Bucket({ value }) {
  if (!value) return null;
  return <span className={`chip ${bucketTone[value] || ""}`}>{String(value).replaceAll("_", " ")}</span>;
}
function SkeletonRows({ rows = 3 }) {
  return <div aria-hidden="true">{Array.from({ length: rows }, (_, index) => (
    <div className="skeleton-row" key={index}><div className="skeleton skeleton-line" /></div>
  ))}</div>;
}
function roleFromToken(token) {
  try { return JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))).role || "student"; }
  catch { return "student"; }
}
function Panel({ title, children, action }) {
  return <section className="panel"><div className="panel-heading"><h2>{title}</h2>{action}</div>{children}</section>;
}
function Empty({ children = "Nothing to show yet. Add a career target and your skill evidence to get started." }) {
  return <p className="empty">{children}</p>;
}
function AuthScreen() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState("login"), [email, setEmail] = useState(""), [password, setPassword] = useState(""), [name, setName] = useState("");
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault(); setError(""); setBusy(true);
    try { mode === "login" ? await login(email, password) : await register(email, password, name); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  return <main className="auth-wrap"><section className="auth-card"><div className="brand-mark">E</div><p className="eyebrow">EDUGRAPH · SKILL INTELLIGENCE</p><h1>{mode === "login" ? "Welcome back" : "Create your account"}</h1><p className="muted">Map your evidence to career skills and build a focused learning plan.</p>
    <form onSubmit={submit} className="stack">{mode === "register" && <label>Full name<input autoComplete="name" required value={name} onChange={e => setName(e.target.value)} /></label>}<label>Email<input type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} /></label><label>Password<input type="password" minLength="8" autoComplete={mode === "login" ? "current-password" : "new-password"} required value={password} onChange={e => setPassword(e.target.value)} /></label>{error && <p className="error">{error}</p>}<button className="primary" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}</button></form>
    <button className="text-button" onClick={() => { setError(""); setMode(mode === "login" ? "register" : "login"); }}>{mode === "login" ? "New to EduGraph? Create an account" : "Already registered? Sign in"}</button></section></main>;
}

function App() {
  const { token, logout } = useAuth();
  const [section, setSection] = useState("Overview"), [profile, setProfile] = useState(blankProfile), [careers, setCareers] = useState([]);
  const [readiness, setReadiness] = useState(null), [skills, setSkills] = useState([]), [gaps, setGaps] = useState([]), [path, setPath] = useState([]);
  const [resources, setResources] = useState([]), [curriculumGaps, setCurriculumGaps] = useState([]), [progress, setProgress] = useState([]), [notes, setNotes] = useState([]);
  const [candidates, setCandidates] = useState([]), [uploadedDocument, setUploadedDocument] = useState(null), [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState(""), [notice, setNotice] = useState("");
  const [apiState, setApiState] = useState("checking"), [loaded, setLoaded] = useState(false);
  const role = useMemo(() => roleFromToken(token), [token]);
  const visibleSections = role === "student" ? sections : ["Overview"];
  const [form, setForm] = useState(blankProfile);
  const setProfileValue = (key, value) => setForm(current => ({ ...current, [key]: value }));

  useEffect(() => {
    if (!token) return;
    let active = true;
    getCareers().then(c => { if (active) { setCareers(c); setApiState("online"); } }).catch(e => { if (active) { setError(e.message); setApiState("offline"); setLoaded(true); } });
    if (role === "student") getProfile().then(p => {
      if (!active) return;
      setProfile(p); setForm({ university: p.university || "", degree: p.degree || "", graduation_year: p.graduation_year || "", target_career_id: p.target_career_id || "" });
    }).catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [token, role]);

  async function refresh() {
    if (role !== "student") return;
    setBusy(true); setError(""); setApiState("checking");
    const tasks = [getReadiness(), getSkills(), getRecommendations(), getProgress()];
    const results = await Promise.allSettled(tasks);
    if (results[0].status === "fulfilled") setReadiness(results[0].value);
    if (results[1].status === "fulfilled") setSkills(results[1].value);
    if (results[2].status === "fulfilled") setResources(results[2].value);
    if (results[3].status === "fulfilled") setProgress(results[3].value);
    const rejected = results.find(result => result.status === "rejected");
    if (rejected) setError(rejected.reason.message);
    setApiState(results.some(result => result.status === "fulfilled") ? "online" : "offline");
    setLoaded(true);
    setBusy(false);
  }
  useEffect(() => { if (token && role === "student") refresh(); }, [token, role]);
  useEffect(() => {
    if (role !== "student" || !token || section !== "Skill gaps" || !profile?.target_career_id) return;
    analyzeCareerGap(profile.target_career_id).then(result => setGaps(result.items || [])).catch(e => setError(e.message));
  }, [token, section, role, profile?.target_career_id]);
  useEffect(() => {
    if (role === "student" && token && section === "Learning path") getLearningPath().then(result => setPath(result.steps || [])).catch(e => setError(e.message));
    if (role === "student" && token && section === "Curriculum") getCurriculumGaps().then(result => setCurriculumGaps(result.gaps || [])).catch(e => setError(e.message));
  }, [token, section, role]);
  useEffect(() => { if (role === "student" && token && section === "Recommendations") getRecommendations().then(setResources).catch(e => setError(e.message)); }, [token, section]);

  async function saveProfile(event) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try { const saved = await updateProfile({ ...form, graduation_year: form.graduation_year ? Number(form.graduation_year) : null, target_career_id: form.target_career_id ? Number(form.target_career_id) : null }); setProfile(saved); setNotice("Profile saved."); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function chooseCareer(id) {
    try { const saved = await updateProfile({ target_career_id: id }); setProfile(saved); setForm(f => ({ ...f, target_career_id: id })); setNotice("Career target updated."); }
    catch (e) { setError(e.message); }
  }
  async function uploadAndExtract(event) {
    event.preventDefault(); if (!file) return;
    setBusy(true); setError(""); setCandidates([]); setNotice("");
    try { const result = await uploadResume(file); setUploadedDocument(result.id); const found = await extractSkills({ document_id: result.id }); setCandidates(found); setNotice(`Resume processed. Review ${found.length} suggested skills before adding them.`); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function commitCandidates() {
    setBusy(true); setError("");
    try { await commitSkills(uploadedDocument, candidates.filter(row => row.selected !== false).map(({ selected, ...row }) => row)); setCandidates([]); setNotice("Selected skills added to your evidence."); await refresh(); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function startLearning(resourceId) {
    try { await startProgress(resourceId); setProgress(await getProgress()); setNotice("Resource added to your learning progress."); setSection("Progress"); }
    catch (e) { setError(e.message); }
  }
  async function completeProgress(id, status) {
    try { await updateProgress(id, status); setProgress(await getProgress()); }
    catch (e) { setError(e.message); }
  }
  async function doWhatIf(event) {
    event.preventDefault(); const formData = new FormData(event.currentTarget); const id = Number(formData.get("skill_id")); const value = Number(formData.get("proficiency"));
    setBusy(true); setError("");
    try { const result = await simulateWhatIf({ [id]: value }); setNotes([`Current readiness ${result.current_score}%`, `Simulated readiness ${result.simulated_score}%`, `Change ${result.delta >= 0 ? "+" : ""}${result.delta}%`]); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  const targetCareer = careers.find(career => career.id === Number(profile?.target_career_id));
  const weakSkills = (readiness?.gaps || []).filter(gap => gap.bucket !== "strong");
  const nextStep = !profile?.target_career_id
    ? "Choose the career you are aiming for — every other view keys off it."
    : !skills.length
      ? "Add evidence from a resume, project or course so your gaps are measured against real work."
      : weakSkills.length
        ? `Build ${weakSkills[0].skill_name} next. It is the highest-priority gap for ${targetCareer?.name || "your target role"}.`
        : "You meet every requirement for this role. Keep your evidence current as it ages.";
  const readinessValue = Math.round(readiness?.score || 0);

  if (!token) return <AuthScreen />;

  return <div className="app-shell"><aside className="sidebar"><a className="brand" href="#overview"><span className="brand-mark">E</span><span>edugraph<small>{role === "student" ? "STUDENT WORKSPACE" : "EDUGRAPH WORKSPACE"}</small></span></a><nav aria-label="Main navigation">{navGroups.map(group => { const items = group.items.filter(item => visibleSections.includes(item)); if (!items.length) return null; return <div className="nav-group" key={group.label}><span className="nav-group-label">{group.label}</span>{items.map(item => { const badge = item === "Skill gaps" ? (readiness?.gaps || []).filter(gap => gap.bucket !== "strong").length : item === "Skills" ? skills.length : item === "Progress" ? progress.length : item === "Recommendations" ? resources.length : 0; return <button key={item} className={section === item ? "nav-item active" : "nav-item"} aria-current={section === item ? "page" : undefined} onClick={() => { setSection(item); setError(""); setNotice(""); }}><span className="nav-dot" aria-hidden="true" />{item}{badge > 0 && <span className="nav-count">{badge}</span>}</button>; })}</div>; })}</nav><div className="sidebar-bottom"><span className="avatar">{(profile?.degree || "S").slice(0, 1).toUpperCase()}</span><span className="user-label">{profile?.degree || "Student account"}<small>{role.replace("_", " ")}</small></span><button className="icon-button" title="Sign out" aria-label="Sign out" onClick={logout}>↗</button></div></aside>
    <main className="workspace"><header className="topbar"><div><p className="eyebrow">YOUR LEARNING WORKSPACE</p><h1>{section}</h1></div><div className="top-actions"><span className={`status-pill${apiState === "online" ? "" : apiState === "offline" ? " is-offline" : " is-checking"}`} role="status"><i aria-hidden="true" />{apiState === "online" ? "API connected" : apiState === "offline" ? "API offline" : "Checking API…"}</span><button className="secondary" onClick={refresh} disabled={busy}>{busy ? "Updating…" : "Refresh"}</button></div></header>
      {error && <div className="banner error-banner" role="alert">{error}<button onClick={() => setError("")}>×</button></div>}{notice && <div className="banner success-banner" role="status">{notice}<button onClick={() => setNotice("")}>×</button></div>}
      {role !== "student" && <Panel title="Student features"><p>Your role is <b>{role.replace("_", " ")}</b>. Student profile and evidence endpoints are restricted to student accounts.</p></Panel>}
      {role === "student" && section === "Overview" && <><div className="welcome-row"><div><h2>Build skills with evidence.</h2><p>See how your experience maps to the career you want.</p></div><button className="primary" onClick={() => setSection(profile?.target_career_id ? "Skill gaps" : "Careers")}>{profile?.target_career_id ? "View my skill gaps" : "Choose a career"}<span> →</span></button></div><div className="momentum"><div className="momentum-ring" style={{ "--value": readinessValue }} role="img" aria-label={`Career readiness ${readinessValue} percent`}><span className="momentum-figure">{loaded ? readinessValue : "–"}<small>%</small></span></div><div className="momentum-body"><h2>{targetCareer?.name || "No career target yet"}</h2><p>{loaded ? `${weakSkills.length} of ${readiness?.gaps?.length || 0} requirements still need work.` : "Measuring your evidence against the role requirements…"}<br />Status: <b>{String(readiness?.status || "not_enough_evidence").replaceAll("_", " ")}</b></p><p className="next-step">Next: {nextStep}</p></div><div className="momentum-actions"><button className="primary" disabled={!profile?.target_career_id} onClick={() => setSection("Learning path")}>Open my learning path</button><button className="secondary" onClick={() => setSection(profile?.target_career_id ? "Skill gaps" : "Careers")}>{profile?.target_career_id ? "Review skill gaps" : "Choose a career"}</button></div></div><div className="stat-grid"><div className="stat-card"><span>CAREER READINESS</span><strong>{loaded ? readinessValue : "–"}<small>%</small></strong><p>{readiness?.status?.replaceAll("_", " ") || "Choose a career target"}</p></div><div className="stat-card"><span>SKILLS WITH EVIDENCE</span><strong>{loaded ? skills.length : "–"}</strong><p>Skills supported by your profile</p></div><div className="stat-card"><span>SKILLS TO BUILD</span><strong>{loaded ? weakSkills.length : "–"}</strong><p>Based on your career requirements</p></div><div className="stat-card"><span>PROFILE COMPLETE</span><strong>{profile?.profile_completion_pct ?? 0}<small>%</small></strong><p>Education, project, skills and career target</p></div></div><div className="two-column"><Panel title="Recommended next steps">{loaded ? <ResourceList items={resources.slice(0, 4)} onStart={startLearning} /> : <SkeletonRows />}</Panel><Panel title="Your skill evidence">{loaded ? <SkillList items={skills.slice(0, 6)} /> : <SkeletonRows />}</Panel></div></>}
      {role === "student" && section === "Profile" && <Panel title="Profile details"><p className="muted">Your profile helps EduGraph match curriculum and careers.</p><form className="form-grid" onSubmit={saveProfile}><label>University<input value={form.university} onChange={e => setProfileValue("university", e.target.value)} maxLength="255" /></label><label>Degree<input value={form.degree} onChange={e => setProfileValue("degree", e.target.value)} maxLength="255" /></label><label>Graduation year<input type="number" min="1950" max="2100" value={form.graduation_year} onChange={e => setProfileValue("graduation_year", e.target.value)} /></label><label>Target career<select value={form.target_career_id} onChange={e => setProfileValue("target_career_id", e.target.value)}><option value="">Select a career</option>{careers.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label><div className="form-actions"><button className="primary" disabled={busy}>Save profile</button><span>{profile?.profile_completion_pct ?? 0}% complete</span></div></form></Panel>}
      {role === "student" && section === "Careers" && <><p className="section-intro">Choose a role to compare its required skills with your evidence.</p><div className="career-grid">{careers.map(career => <article className={Number(profile?.target_career_id) === career.id ? "career-card selected" : "career-card"} key={career.id}><div className="career-icon">{career.name.slice(0, 1)}</div><h3>{career.name}</h3><p>{career.description || "Explore the skills and learning areas for this role."}</p><button className={Number(profile?.target_career_id) === career.id ? "secondary" : "primary"} onClick={() => chooseCareer(career.id)}>{Number(profile?.target_career_id) === career.id ? "Current target" : "Set as target"}</button></article>)}</div>{!careers.length && <Empty>Career catalogue is empty. Run the backend data seed script first.</Empty>}</>}
      {role === "student" && section === "Skills" && <Panel title="Skills supported by your evidence" action={<button className="secondary" onClick={() => setSection("Resume")}>Add resume evidence</button>}><p className="section-intro">Every skill below is backed by evidence you added. Scores are evidence-weighted, so a certification carries more than a single line on a resume.</p><SkillList items={skills} /></Panel>}
      {role === "student" && section === "Resume" && <><Panel title="Upload a resume"><p className="muted">PDF and DOCX files up to 10 MB. Suggested skills are reviewed before they are saved.</p><form className="upload-form" onSubmit={uploadAndExtract}><input type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={e => setFile(e.target.files?.[0] || null)} required /><button className="primary" disabled={busy || !file}>{busy ? "Processing…" : "Upload and find skills"}</button></form></Panel>{candidates.length > 0 && <Modal open title="Review extracted skills" onClose={() => setCandidates([])}><p className="muted">Uncheck anything that is not genuinely evidenced — nothing is saved until you confirm.</p><div className="candidate-list">{candidates.map(candidate => <label key={candidate.skill_id} className="candidate"><input type="checkbox" checked={candidate.selected !== false} onChange={e => setCandidates(rows => rows.map(row => row.skill_id === candidate.skill_id ? { ...row, selected: e.target.checked } : row))} /><span><b>{candidate.skill_name}</b><small>Matched “{candidate.matched_text}” · {candidate.match_type}</small></span><strong>{Math.round(candidate.confidence * 100)}%</strong></label>)}</div><div className="form-actions"><button className="primary" onClick={commitCandidates} disabled={busy}>{busy ? "Saving…" : `Add ${candidates.filter(row => row.selected !== false).length} skills to my evidence`}</button><button className="secondary" onClick={() => setCandidates([])}>Discard</button></div></Modal>}</>}
      {role === "student" && section === "Skill gaps" && <Panel title={targetCareer?.name || "Career skill gaps"}><p className="section-intro">What {targetCareer?.name || "your target role"} expects, measured against your evidence. <b>Missing</b> means no evidence yet; <b>weak</b> means evidence sits below the expected level.</p><GapList items={gaps} /></Panel>}
      {role === "student" && section === "Learning path" && <Panel title="Prerequisite-aware learning plan"><p className="section-intro">Ordered so each skill's prerequisites come first — work from the top down.</p><ol className="path-list">{path.map((step, index) => <li key={step.skill_id}><span className="step-index">{String(index + 1).padStart(2, "0")}</span><div><b>{step.skill_name}</b><p>Current {Math.round(step.proficiency * 100)}% · target {Math.round(step.target_proficiency * 100)}%</p></div><Bucket value={step.bucket} /><span className="tag">Priority {step.priority}</span></li>)}</ol>{!path.length && <Empty />}</Panel>}
      {role === "student" && section === "Recommendations" && <Panel title="Learning resources matched to your gaps"><p className="section-intro">Ranked by how much of your unmet requirement each resource covers, weighted by requirement importance.</p><ResourceList items={resources} onStart={startLearning} /></Panel>}
      {role === "student" && section === "Progress" && <Panel title="My learning progress"><p className="section-intro">Resources you have started, with the status you set. Update it as you go.</p>{progress.length ? <div className="list">{progress.map(item => <div className="list-row" key={item.id}><div><b>{resources.find(resource => resource.id === item.resource_id)?.title || `Resource #${item.resource_id ?? "custom"}`}</b><small>Updated {new Date(item.updated_at).toLocaleDateString()}</small></div><select aria-label="Progress status" value={item.status} onChange={e => completeProgress(item.id, e.target.value)}><option value="not_started">Not started</option><option value="in_progress">In progress</option><option value="completed">Completed</option><option value="paused">Paused</option></select></div>)}</div> : <Empty>Start a recommended resource to track your progress here.</Empty>}</Panel>}
      {role === "student" && section === "Curriculum" && <Panel title="Skills not covered by your curriculum"><p className="section-intro">Requirements for your target role that no subject in your university's curriculum covers.</p><GapList items={curriculumGaps} />{!curriculumGaps.length && <Empty>Choose a university and target career to check curriculum coverage.</Empty>}</Panel>}
      {role === "student" && section === "What if" && <><Panel title="Try a hypothetical skill improvement"><p className="muted">This simulation doesn’t change your saved evidence or profile.</p><form className="inline-form" onSubmit={doWhatIf}><label>Skill<select name="skill_id" required>{(readiness?.gaps || []).map(gap => <option key={gap.skill_id} value={gap.skill_id}>{gap.skill_name}</option>)}</select></label><label>Hypothetical proficiency<input name="proficiency" type="number" min="0" max="1" step="0.05" defaultValue="0.8" required /></label><button className="primary" disabled={busy}>Simulate</button></form>{!readiness?.gaps?.length && <Empty />}</Panel>{notes.length > 0 && <div className="stat-grid simulation">{notes.map(item => <div className="stat-card" key={item}><p>{item}</p></div>)}</div>}</>}
      {role === "teacher" && <Panel title="Teacher tools"><p>Teacher endpoints are available to accounts assigned the teacher role.</p><TeacherStudents /></Panel>}
      {role === "placement_admin" && <Panel title="Placement analytics"><AdminAnalytics /></Panel>}
    </main></div>;
}
function SkillList({ items }) {
  if (!items?.length) return <Empty />;
  return <div className="list">{items.map(item => <div className="list-row" key={item.skill_id}><div><b>{item.skill_name}</b><small>{item.status?.replaceAll("_", " ") || "Skill evidence"}</small></div><div className="meter-wrap"><div className="meter"><i style={{ width: `${Math.min(100, item.proficiency)}%` }} /></div><span>{Math.round(item.proficiency)}%</span></div></div>)}</div>;
}
function GapList({ items }) {
  if (!items?.length) return <Empty />;
  return <div className="list">{items.map(item => <div className="list-row" key={item.skill_id}><div><b>{item.skill_name}</b><small>{item.reason || `importance ${item.importance}`}</small></div><Bucket value={item.bucket} /><div className="gap-values"><span>Current {Math.round((item.proficiency || 0) * 100)}%</span><span>Target {Math.round((item.target_proficiency || 0) * 100)}%</span></div></div>)}</div>;
}
function ResourceList({ items, onStart }) {
  if (!items?.length) return <Empty>Nothing recommended yet. Choose a career and add skill evidence first.</Empty>;
  return <div className="list">{items.map(item => <div className="resource-row" key={item.id}><div><b>{item.title}</b><small>{item.resource_type || "Learning resource"}{item.skill_ids?.length ? ` · ${item.skill_ids.length} matching skills` : ""}</small>{item.description && <p>{item.description}</p>}</div><div className="resource-actions">{item.relevance != null && <span className="tag">{Math.round(item.relevance * 100)}% match</span>}{onStart && <button className="secondary" onClick={() => onStart(item.id)}>Track progress</button>}{item.url && <a href={item.url} target="_blank" rel="noreferrer">Open resource ↗</a>}</div></div>)}</div>;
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
  return <>{error && <p className="error">{error}</p>}{notice && <p className="success-text">{notice}</p>}<div className="list">{rows.map(row => <div className="list-row" key={row.student_id}><b>{row.full_name}</b><span>{row.readiness}% ready</span><span>{row.top_gaps.length} top gaps</span><button className="secondary" onClick={() => openStudent(row.student_id)}>View</button></div>)}{!rows.length && <Empty>No students are assigned to your classroom yet.</Empty>}</div>{selected && <div className="teacher-detail"><h3>{selected.full_name} · {selected.readiness.score}% readiness</h3><GapList items={selected.gaps} /><form className="inline-form" onSubmit={addNote}><label>Guidance note<input value={note} onChange={e => setNote(e.target.value)} maxLength="10000" required /></label><button className="primary">Save note</button></form></div>}</>;
}
function AdminAnalytics() {
  const [rows, setRows] = useState([]), [overview, setOverview] = useState(null), [error, setError] = useState("");
  useEffect(() => {
    Promise.all([request("/admin/analytics/careers"), request("/admin/analytics/overview")])
      .then(([careers, totals]) => { setRows(careers); setOverview(totals); })
      .catch(e => setError(e.message));
  }, []);
  return error ? <p className="error">{error}</p> : <><p className="muted">{overview?.total_students ?? 0} student profiles across {overview?.career_distribution?.length ?? 0} career groups.</p><div className="career-grid">{rows.map(row => <article className="career-card" key={row.career_id}><h3>{row.career_name}</h3><p>{row.target_student_count} target students · {row.average_readiness}% average readiness</p><small>Common gaps: {row.common_missing_skills.map(skill => skill.skill_name).join(", ") || "none"}</small></article>)}</div></>;
}

export default function RootApp() {
  return <AuthProvider><App /></AuthProvider>;
}
