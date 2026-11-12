import { useCallback, useEffect, useRef, useState } from "react";
import { navigate } from "../../router";
import { analyzeCareerGap, getReadiness } from "../../services/learningApi";
import { getCareers } from "../../services/careerApi";
import {
  getEducation, getProfile, getProjects, saveEducation, saveProject, updateProfile, uploadResume,
} from "../../services/profileApi";
import { claimSkills, commitSkills, extractSkills, getSkillCatalog, getSkills } from "../../services/skillApi";

const STEPS = [
  ["education", "Education"], ["project", "Projects"], ["skills", "Skills"], ["career", "Target career"],
];

const stepComplete = (profile, step) => ({
  education: profile?.has_education,
  project: profile?.has_project,
  skills: profile?.has_skills,
  career: profile?.has_target_career,
}[step] === true);

export default function StudentOnboarding({ initialStep = "education", onProfileChange, onSignOut }) {
  const [step, setStep] = useState(initialStep);
  const [profile, setProfile] = useState(null), [education, setEducation] = useState([]), [projects, setProjects] = useState([]);
  const [skills, setSkills] = useState([]), [catalog, setCatalog] = useState([]), [careers, setCareers] = useState([]);
  const [loading, setLoading] = useState(true), [loadError, setLoadError] = useState("");
  const [busy, setBusy] = useState(false), [error, setError] = useState(""), [notice, setNotice] = useState("");
  const [retryLoad, setRetryLoad] = useState(0);
  const [educationForm, setEducationForm] = useState({ institution: "", degree: "", start_date: "", end_date: "", university: "", graduation_year: "" });
  const [projectForm, setProjectForm] = useState({ title: "", description: "", url: "", start_date: "", end_date: "" });
  const [selectedClaims, setSelectedClaims] = useState([]), [file, setFile] = useState(null);
  const [documentId, setDocumentId] = useState(null), [candidates, setCandidates] = useState([]);
  const [analysis, setAnalysis] = useState(null), [analysisLoading, setAnalysisLoading] = useState(false), [analysisError, setAnalysisError] = useState("");
  const analysisForCareer = useRef(null);

  useEffect(() => { setStep(STEPS.some(([id]) => id === initialStep) ? initialStep : "education"); }, [initialStep]);

  const reloadPersisted = useCallback(async (showLoading = false) => {
    if (showLoading) setLoading(true);
    setLoadError("");
    try {
      const [nextProfile, nextEducation, nextProjects, nextSkills, nextCatalog, nextCareers] = await Promise.all([
        getProfile(), getEducation(), getProjects(), getSkills(), getSkillCatalog(), getCareers(),
      ]);
      setProfile(nextProfile);
      setEducation(nextEducation);
      setProjects(nextProjects);
      setSkills(nextSkills);
      setCatalog(nextCatalog);
      setCareers(nextCareers);
      setEducationForm({
        institution: nextEducation[0]?.institution || nextProfile.university || "",
        degree: nextEducation[0]?.degree || nextProfile.degree || "",
        start_date: nextEducation[0]?.start_date || "",
        end_date: nextEducation[0]?.end_date || "",
        university: nextProfile.university || nextEducation[0]?.institution || "",
        graduation_year: nextProfile.graduation_year || "",
      });
      setProjectForm({
        title: nextProjects[0]?.title || "", description: nextProjects[0]?.description || "",
        url: nextProjects[0]?.url || "", start_date: nextProjects[0]?.start_date || "",
        end_date: nextProjects[0]?.end_date || "",
      });
      onProfileChange(nextProfile);
      return nextProfile;
    } catch (requestError) {
      setLoadError(requestError.message || "Could not load your saved onboarding progress.");
      return null;
    } finally {
      if (showLoading) setLoading(false);
    }
  }, [onProfileChange]);

  useEffect(() => { reloadPersisted(true); }, [reloadPersisted, retryLoad]);

  const runAnalysis = useCallback(async careerId => {
    setAnalysisLoading(true);
    setAnalysisError("");
    try {
      const [gapResult, readinessResult] = await Promise.all([
        analyzeCareerGap(careerId), getReadiness(),
      ]);
      setAnalysis({ careerId, requirements: gapResult.items || [], readiness: readinessResult });
      return true;
    } catch (requestError) {
      setAnalysisError(requestError.message || "The career target was saved, but analysis could not be loaded.");
      return false;
    } finally {
      setAnalysisLoading(false);
    }
  }, []);

  useEffect(() => {
    const careerId = profile?.target_career_id;
    if (!careerId || loading || analysisForCareer.current === careerId) return;
    analysisForCareer.current = careerId;
    runAnalysis(careerId);
  }, [profile?.target_career_id, loading, runAnalysis]);

  function selectStep(nextStep) {
    setStep(nextStep);
    setError(""); setNotice("");
    navigate(`/onboarding?step=${nextStep}`);
  }

  async function saveEducationStep(event) {
    event.preventDefault();
    setBusy(true); setError(""); setNotice("");
    try {
      await updateProfile({
        university: educationForm.university.trim(),
        degree: educationForm.degree.trim() || null,
        graduation_year: educationForm.graduation_year ? Number(educationForm.graduation_year) : null,
      });
      const record = {
        institution: educationForm.institution.trim(), degree: educationForm.degree.trim() || null,
        start_date: educationForm.start_date || null, end_date: educationForm.end_date || null,
      };
      await saveEducation(record, education[0]?.id);
      const updated = await reloadPersisted();
      if (updated?.has_education) setNotice("Education and profile information saved.");
    } catch (requestError) {
      setError(requestError.message || "Could not save education. Your existing entries are unchanged.");
      await reloadPersisted();
    } finally { setBusy(false); }
  }

  async function saveProjectStep(event) {
    event.preventDefault();
    setBusy(true); setError(""); setNotice("");
    try {
      await saveProject({
        title: projectForm.title.trim(), description: projectForm.description.trim() || null,
        url: projectForm.url.trim() || null, start_date: projectForm.start_date || null,
        end_date: projectForm.end_date || null,
      }, projects[0]?.id);
      const updated = await reloadPersisted();
      if (updated?.has_project) setNotice("Project information saved.");
    } catch (requestError) {
      setError(requestError.message || "Could not save project information.");
      await reloadPersisted();
    } finally { setBusy(false); }
  }

  async function uploadAndReview(event) {
    event.preventDefault();
    if (!file || busy) return;
    setBusy(true); setError(""); setNotice(""); setCandidates([]);
    try {
      const document = await uploadResume(file);
      if (document.job?.status !== "completed") {
        throw new Error(document.job?.error_message || "The resume could not be read. Try a text-based PDF or DOCX file.");
      }
      const suggestions = await extractSkills({ document_id: document.id });
      setDocumentId(document.id);
      setCandidates(suggestions.map(candidate => ({ ...candidate, selected: true })));
      setNotice(suggestions.length
        ? `Found ${suggestions.length} skill suggestions. Review them before saving.`
        : "Resume text was read, but no skills matched the catalog. Check that the resume names skills explicitly and that the skill catalog is populated.");
    } catch (requestError) {
      setError(requestError.message || "Resume processing failed. Try another PDF or DOCX file.");
    } finally { setBusy(false); }
  }

  async function saveReviewedSkills() {
    if (!documentId || busy) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await commitSkills(documentId, candidates.filter(row => row.selected).map(({ selected, ...row }) => row));
      setCandidates([]); setDocumentId(null);
      const updated = await reloadPersisted();
      if (updated?.has_skills) setNotice("Reviewed resume suggestions were saved as preliminary evidence.");
    } catch (requestError) {
      setError(requestError.message || "Could not save the reviewed skills.");
      await reloadPersisted();
    } finally { setBusy(false); }
  }

  async function saveSkillClaims() {
    if (!selectedClaims.length || busy) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await claimSkills(selectedClaims);
      setSelectedClaims([]);
      const updated = await reloadPersisted();
      if (updated?.has_skills) setNotice("Self-reported skills saved as claims, not verified mastery.");
    } catch (requestError) {
      setError(requestError.message || "Could not save those skill claims.");
      await reloadPersisted();
    } finally { setBusy(false); }
  }

  async function chooseCareer(event) {
    const careerId = Number(event.target.value);
    if (!careerId || busy) return;
    setBusy(true); setError(""); setNotice(""); setAnalysis(null); setAnalysisError("");
    try {
      const saved = await updateProfile({ target_career_id: careerId });
      setProfile(saved); onProfileChange(saved); analysisForCareer.current = careerId;
      setNotice("Target career saved. Loading your gap and readiness analysis…");
      const analyzed = await runAnalysis(careerId);
      setNotice(analyzed ? "Target career saved and analysis updated." : "Target career saved. Retry the analysis below.");
    } catch (requestError) {
      setError(requestError.message || "Could not save this career target.");
    } finally { setBusy(false); }
  }

  const completeCount = STEPS.filter(([id]) => stepComplete(profile, id)).length;
  const selectedCareer = careers.find(career => career.id === Number(profile?.target_career_id));

  if (loading) return <main className="onboarding-shell"><p role="status">Loading your saved onboarding progress…</p></main>;
  if (loadError) return (
    <main className="onboarding-shell">
      <section className="onboarding-card"><p className="eyebrow">EduGraph · Student setup</p><h1>We couldn&apos;t load your progress</h1>
        <p className="error" role="alert">{loadError}</p>
        <button className="primary" onClick={() => setRetryLoad(value => value + 1)}>Try again</button>
        <button className="secondary" onClick={onSignOut}>Sign out</button>
      </section>
    </main>
  );

  return (
    <main className="onboarding-shell">
      <header className="onboarding-header">
        <button type="button" className="brand" onClick={() => navigate("/onboarding")}><span className="brand-mark">EG</span><span className="brand-name">EduGraph</span></button>
        <button type="button" className="secondary" onClick={onSignOut}>Sign out</button>
      </header>
      <section className="onboarding-card">
        <p className="eyebrow">First-time student setup</p>
        <h1>Build your starting profile</h1>
        <p className="muted">Your saved progress is loaded from your EduGraph account. Complete each section to open your dashboard.</p>
        <p className="onboarding-progress" role="status">{completeCount} of {STEPS.length} steps complete · {profile?.profile_completion_pct ?? 0}%</p>
        <nav className="onboarding-steps" aria-label="Onboarding steps">
          {STEPS.map(([id, label], index) => (
            <button type="button" key={id} aria-current={step === id ? "step" : undefined}
              className={`onboarding-step${step === id ? " is-current" : ""}${stepComplete(profile, id) ? " is-complete" : ""}`}
              onClick={() => selectStep(id)}>
              <span>{stepComplete(profile, id) ? "✓" : index + 1}</span>{label}
            </button>
          ))}
        </nav>
        {error && <p className="error" role="alert">{error}</p>}
        {notice && <p className="success" role="status">{notice}</p>}

        {step === "education" && <section aria-labelledby="education-heading">
          <h2 id="education-heading">Education and profile</h2>
          <p className="muted">Add your institution and education record. Graduation year alone does not complete this step.</p>
          <form className="form-grid" onSubmit={saveEducationStep}>
            <label>University / institution<input required maxLength="255" value={educationForm.university} onChange={event => setEducationForm({ ...educationForm, university: event.target.value })} /></label>
            <label>Education record institution<input required maxLength="255" value={educationForm.institution} onChange={event => setEducationForm({ ...educationForm, institution: event.target.value })} /></label>
            <label>Degree<input maxLength="255" value={educationForm.degree} onChange={event => setEducationForm({ ...educationForm, degree: event.target.value })} /></label>
            <label>Graduation year<input type="number" min="1950" max="2100" value={educationForm.graduation_year} onChange={event => setEducationForm({ ...educationForm, graduation_year: event.target.value })} /></label>
            <label>Education start date<input type="date" value={educationForm.start_date} onChange={event => setEducationForm({ ...educationForm, start_date: event.target.value })} /></label>
            <label>Education end date<input type="date" value={educationForm.end_date} onChange={event => setEducationForm({ ...educationForm, end_date: event.target.value })} /></label>
            <button className="primary" disabled={busy}>{busy ? "Saving…" : "Save education"}</button>
          </form>
          {education.length > 0 && <p className="muted">Saved: {education[0].institution}{education.length > 1 ? ` · ${education.length} education records` : ""}</p>}
        </section>}

        {step === "project" && <section aria-labelledby="project-heading">
          <h2 id="project-heading">Project information</h2>
          <p className="muted">A real project record completes this step; education dates do not count as project experience.</p>
          <form className="form-grid" onSubmit={saveProjectStep}>
            <label>Project title<input required maxLength="255" value={projectForm.title} onChange={event => setProjectForm({ ...projectForm, title: event.target.value })} /></label>
            <label>Project URL<input type="url" maxLength="1024" value={projectForm.url} onChange={event => setProjectForm({ ...projectForm, url: event.target.value })} /></label>
            <label className="onboarding-wide">Description<textarea maxLength="10000" rows="4" value={projectForm.description} onChange={event => setProjectForm({ ...projectForm, description: event.target.value })} /></label>
            <label>Start date<input type="date" value={projectForm.start_date} onChange={event => setProjectForm({ ...projectForm, start_date: event.target.value })} /></label>
            <label>End date<input type="date" value={projectForm.end_date} onChange={event => setProjectForm({ ...projectForm, end_date: event.target.value })} /></label>
            <button className="primary" disabled={busy}>{busy ? "Saving…" : "Save project"}</button>
          </form>
          {projects.length > 0 && <p className="muted">Saved: {projects[0].title}{projects.length > 1 ? ` · ${projects.length} projects` : ""}</p>}
        </section>}

        {step === "skills" && <section aria-labelledby="skills-heading">
          <h2 id="skills-heading">Skills and supporting evidence</h2>
          <p className="muted">Resume upload is optional. Resume matches are suggestions for your review and remain preliminary evidence, not verified mastery. You can also select skills as self-reported claims.</p>
          <form className="form-grid" onSubmit={uploadAndReview}>
            <label className="onboarding-wide">Resume (PDF or DOCX)<input type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={event => setFile(event.target.files?.[0] || null)} /></label>
            <button className="secondary" disabled={busy || !file}>{busy ? "Processing…" : "Upload and review suggestions"}</button>
          </form>
          {candidates.length > 0 && <div className="onboarding-review">
            <h3>Review resume suggestions</h3>
            {candidates.map(candidate => <label className="candidate" key={candidate.skill_id}>
              <input type="checkbox" checked={candidate.selected} onChange={event => setCandidates(rows => rows.map(row => row.skill_id === candidate.skill_id ? { ...row, selected: event.target.checked } : row))} />
              <span><b>{candidate.skill_name}</b><small>Matched “{candidate.matched_text}” · {candidate.match_type} · preliminary</small></span>
            </label>)}
            <button type="button" className="primary" disabled={busy || !candidates.some(row => row.selected)} onClick={saveReviewedSkills}>{busy ? "Saving…" : "Save reviewed skills"}</button>
          </div>}
          <div className="onboarding-claims">
            <h3>Or add self-reported skills</h3>
            <label>Select skills from the catalog<select multiple size="6" value={selectedClaims.map(String)} onChange={event => setSelectedClaims([...event.target.selectedOptions].map(option => Number(option.value)))}>
              {catalog.map(skill => <option key={skill.id} value={skill.id}>{skill.name}</option>)}
            </select></label>
            <p className="muted">Claims have zero measured proficiency until supporting evidence is added.</p>
            <button type="button" className="secondary" disabled={busy || !selectedClaims.length} onClick={saveSkillClaims}>{busy ? "Saving…" : "Save self-reported skills"}</button>
          </div>
          {skills.length > 0 && <p className="muted">Saved skills: {skills.map(skill => `${skill.skill_name} (${skill.status})`).join(", ")}</p>}
        </section>}

        {step === "career" && <section aria-labelledby="career-heading">
          <h2 id="career-heading">Choose a target career</h2>
          <p className="muted">EduGraph will compare your saved skill evidence with the selected career requirements.</p>
          <label>Target career<select value={profile?.target_career_id || ""} onChange={chooseCareer} disabled={busy}>
            <option value="">Select a career</option>{careers.map(career => <option key={career.id} value={career.id}>{career.name}</option>)}
          </select></label>
          {!loading && careers.length === 0 && <p className="muted" role="alert">No careers are available in this database. Confirm the backend is connected to the expected database and that its career catalog is seeded.</p>}
          {analysisLoading && <p role="status">Analyzing the selected career…</p>}
          {analysisError && <div className="error" role="alert"><p>{analysisError}</p><button type="button" className="secondary" disabled={analysisLoading} onClick={() => runAnalysis(profile.target_career_id)}>Retry analysis</button></div>}
          {analysis && <div className="onboarding-analysis" role="status">
            <h3>{selectedCareer?.name || "Career"} analysis</h3>
            <p>Readiness: {analysis.readiness.status.replaceAll("_", " ")} · {Math.round(analysis.readiness.score)}%</p>
            <p>{analysis.requirements.length} career requirements analyzed; {analysis.requirements.filter(item => item.bucket !== "strong").length} need more evidence.</p>
          </div>}
          {profile?.has_target_career && <p className="success">Target career is saved.</p>}
        </section>}

        <footer className="onboarding-footer">
          <span>{stepComplete(profile, step) ? "This step is saved." : "This step is still incomplete."}</span>
          {profile?.onboarding_complete
            ? <button type="button" className="primary" onClick={() => navigate("/dashboard/student")}>Open student dashboard</button>
            : <div>
              {STEPS.filter(([id]) => id !== step).map(([id, label]) => <button type="button" className="nav-link" key={id} onClick={() => selectStep(id)}>Go to {label}</button>)}
            </div>}
        </footer>
      </section>
    </main>
  );
}
