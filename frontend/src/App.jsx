import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { navigate, useHashRoute } from "./router";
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
import AiCoachPanel from "./components/dashboard/AiCoachPanel";
import StudentDashboard from "./components/dashboard/StudentDashboard";
import TeacherDashboard from "./components/dashboard/TeacherDashboard";
import AdminDashboard from "./components/dashboard/AdminDashboard";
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
import StudentAssessments from "./components/assessments/StudentAssessments";
import TeacherAssessments from "./components/assessments/TeacherAssessments";
import EnrollmentPanel from "./components/enrollment/EnrollmentPanel";
import StudentOnboarding from "./components/onboarding/StudentOnboarding";
import { greeting, humanize } from "./utils/formatters";

/* Route ids used by the top nav and footer map onto the internal section names
   the data effects already key off, so no fetching logic has to move. */
const ROUTES = {
  dashboard: "Overview", skills: "Skills", careers: "Careers",
  gap: "Skill gaps", path: "Learning path", profile: "Profile",
  coach: "AI Coach", resume: "Resume", recommendations: "Recommendations", progress: "Progress",
  curriculum: "Curriculum", whatif: "What if", exams: "Assessments", classrooms: "Classrooms",
  teacher: "Teacher dashboard", students: "Teacher students", assessments: "Teacher assessments", enrollment: "Enrollment requests",
  admin: "Admin dashboard", adminAnalytics: "Admin analytics",
};
const NAV_FOR_SECTION = {
  Overview: "dashboard", Skills: "skills", Careers: "careers",
  "Skill gaps": "gap", "Learning path": "path", Profile: "profile",
  "AI Coach": "coach", Assessments: "exams",
  "Resume": "resume", Recommendations: "recommendations", Progress: "progress",
  Curriculum: "curriculum", "What if": "whatif",
  "Teacher dashboard": "teacher", "Teacher students": "students",
  "Teacher assessments": "assessments", Classrooms: "classrooms", "Enrollment requests": "enrollment",
  "Admin dashboard": "admin", "Admin analytics": "adminAnalytics",
};
/* Role-scoped sections: the top nav, footer, and renderer only offer what the
   account may open. This is a UX guard, not the security boundary — every API
   request is re-authorized against the persisted role on the server, so a
   client that bypasses this list still gets 401/403/404 from the backend. */
const STUDENT_SECTIONS = ["Overview", "Skills", "Careers", "Skill gaps", "Learning path",
  "AI Coach", "Assessments", "Profile", "Resume", "Recommendations", "Progress", "Curriculum", "What if"];
const SECTIONS_FOR_ROLE = {
  student: [...STUDENT_SECTIONS, "Classrooms"],
  teacher: ["Teacher dashboard", "Teacher students", "Teacher assessments", "Enrollment requests"],
  placement_admin: ["Admin dashboard", "Admin analytics"],
};
const HOME_FOR_ROLE = {
  student: "Overview", teacher: "Teacher dashboard", placement_admin: "Admin dashboard",
};
const NAV_FOR_ROLE = {
  student: [...NAV_ITEMS, { id: "classrooms", label: "Classrooms" }, { id: "exams", label: "Assessments" }],
  teacher: [{ id: "teacher", label: "Dashboard" }, { id: "students", label: "Students" }, { id: "enrollment", label: "Enrollment requests" }, { id: "assessments", label: "Assessments" }],
  placement_admin: [{ id: "admin", label: "Dashboard" }, { id: "adminAnalytics", label: "Analytics" }],
};
/* URL-facing role slugs. Login/register routes carry the role picked on the
   landing page so the form can name the account type it opens — but only as a
   label: the account's real role always comes back from GET /auth/me. */
const SLUG_FOR_ROLE = { student: "student", teacher: "teacher", placement_admin: "admin" };
const ROLE_FOR_SLUG = {
  student: "student", teacher: "teacher",
  admin: "placement_admin", administrator: "placement_admin", placement_admin: "placement_admin",
};
const ROLE_LABEL = { student: "Student", teacher: "Teacher", placement_admin: "Administrator" };
const ROLE_PICKER = [
  { role: "student", slug: "student", label: "Student", blurb: "Track skills, take assessments, and plan your path to a career." },
  { role: "teacher", slug: "teacher", label: "Teacher", blurb: "Run classrooms, guide students, and publish assessments." },
  { role: "placement_admin", slug: "admin", label: "Administrator", blurb: "See institution-level placement analytics — aggregates only." },
];
const normaliseRoleParam = value => ROLE_FOR_SLUG[value] || null;
/* The three routes that render for signed-out visitors; anything else with no
   session redirects to `/` (the landing page) instead of looping. */
const LOGGED_OUT_PATHS = new Set(["choose-role", "login", "register", "verify-email"]);

const bucketTone = { strong: "met", moderate: "medium", weak: "high", missing: "critical" };
const formatCount = (singular, count = 0) => `${count} ${count === 1 ? singular : `${singular}s`}`;

/* Head copy per section so the shell labels every page the same way. */
const PAGE_HEAD = {
  Overview: ["Dashboard", "How your evidence maps to the career you are aiming for."],
  Skills: ["Skills", "Every skill below is backed by evidence you added — scores are evidence-weighted."],
  Careers: ["Career browser", "Choose a role to compare its required skills with your evidence."],
  "Skill gaps": ["Skill gap analysis", "Requirements for your target role, measured against your evidence."],
  "Learning path": ["Learning path", "A prerequisite-ordered plan — work from the top down."],
  "AI Coach": ["AI Coach", "Ask questions grounded in your own skills, evidence, career gaps, and learning path."],
  Assessments: ["Assessments", "Your classroom's published tests — taken in exam mode and graded into your skill evidence."],
  Profile: ["Profile", "Your profile helps EduGraph match curriculum and careers."],
  Resume: ["Resume upload", "PDF and DOCX files up to 10 MB. Suggested skills are reviewed before they are saved."],
  Recommendations: ["Recommendations", "Ranked by how much of each unmet requirement a resource covers."],
  Progress: ["Progress", "Resources you have started, with the status you set."],
  Curriculum: ["Curriculum gap", "Requirements no subject in your university's curriculum covers."],
  "What if": ["What-if simulator", "Test a hypothetical improvement without changing your saved evidence."],
  "Teacher dashboard": ["Dashboard", "Your assigned classrooms and the students in them."],
  "Teacher students": ["Students", "Readiness and guidance notes for students in classrooms you own."],
  "Teacher assessments": ["Assessments", "Create and manage assessments for your assigned classrooms."],
  Classrooms: ["Classrooms", "Browse available classrooms and request enrollment. The catalog is unfiltered."],
  "Enrollment requests": ["Enrollment requests", "Review requests for classrooms assigned to you."],
  "Admin dashboard": ["Dashboard", "Institution-level view across students, teachers, and classrooms."],
  "Admin analytics": ["Placement analytics", "Career-level aggregates — never individual student records."],
};

function Bucket({ value }) {
  if (!value) return null;
  return <span className={`badge tone-${bucketTone[value] || "medium"}`}>{String(value).replaceAll("_", " ")}</span>;
}

/* The token itself is never decoded for authorization here anymore: `role`
   stays null until GET /auth/me returns the identity FastAPI re-verifies per
   request (RBAC runs against the persisted role, not the JWT claim). */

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

function AuthScreen({ mode, selectedRole, onVerified, onFlow, onBack }) {
  const { login, register, registerTeacher, logout, resendVerification } = useAuth();
  const [email, setEmail] = useState(""), [password, setPassword] = useState(""), [confirmPassword, setConfirmPassword] = useState(""), [name, setName] = useState("");
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const [actualRole, setActualRole] = useState(null);
  const [errorCode, setErrorCode] = useState(""), [verificationPending, setVerificationPending] = useState(false);
  const [registeredRole, setRegisteredRole] = useState("student");
  const [resendBusy, setResendBusy] = useState(false), [resendMessage, setResendMessage] = useState("");
  const isLogin = mode !== "register";
  const authPath = isLogin ? "login" : "register";
  const roleLabel = selectedRole ? ROLE_LABEL[selectedRole] : null;

  /* Switching mode or role starts the attempt over: a role-mismatch warning
     must not follow the user into the next sign-in. */
  useEffect(() => {
    setError(""); setErrorCode(""); setActualRole(null); setVerificationPending(false); setRegisteredRole("student"); setResendMessage("");
  }, [mode, selectedRole]);

  async function submit(event) {
    event.preventDefault(); setError(""); setActualRole(null); setBusy(true); onFlow(true);
    try {
      if (!isLogin) {
        if (selectedRole === "teacher") {
          if (password !== confirmPassword) {
            setError("Passwords do not match.");
            return;
          }
          await registerTeacher(email, password, name, confirmPassword);
          setRegisteredRole("teacher");
        } else {
          await register(email, password, name);
          setRegisteredRole("student");
        }
        setVerificationPending(true);
        return;
      }
      await login(email, password);
      /* The token is stored now, but the workspace it may open is the server's
         call: GET /auth/me re-derives role from the session, and a selected
         role that disagrees with it ends the session instead of routing in. */
      const who = await getMe();
      if (selectedRole && who.role !== selectedRole) {
        setActualRole(who.role);
        logout();
        setError(`This account is a ${ROLE_LABEL[who.role] || who.role} account, but the ${roleLabel} sign-in was opened. No session was kept — switch below or sign in with the matching account.`);
        return;
      }
      onVerified(who);
      navigate(`/dashboard/${SLUG_FOR_ROLE[who.role] || "student"}`, { replace: true });
    } catch (e) { setError(e.message); setErrorCode(e.code || ""); }
    finally { setBusy(false); onFlow(false); }
  }
  async function resend() {
    setResendBusy(true); setResendMessage(""); setError("");
    try {
      const result = await resendVerification(email);
      setResendMessage(result.message || "If this account needs verification, an email will be sent shortly.");
    } catch (e) { setError(e.message || "Could not request a verification email."); }
    finally { setResendBusy(false); }
  }
  const pickRole = role => navigate(`/${authPath}?role=${SLUG_FOR_ROLE[role]}`);
  const switchMode = () => navigate(`/${isLogin ? "register" : "login"}${selectedRole ? `?role=${SLUG_FOR_ROLE[selectedRole]}` : ""}`);
  const rolePicker = (
    <>
      <div className="auth-role-picker" role="group" aria-label="Account type">
        {ROLE_PICKER.map(option => (
          <button
            key={option.role} type="button" data-role={option.slug}
            className={`auth-role-chip${selectedRole === option.role ? " is-active" : ""}`}
            aria-pressed={selectedRole === option.role}
            onClick={() => pickRole(option.role)}
          >{option.label}</button>
        ))}
      </div>
      <p className="auth-role-note">
        {roleLabel
          ? <>{isLogin ? "Signing in to the" : "Creating a"} <b>{roleLabel}</b> {isLogin ? "workspace." : "account."}</>
          : "Select the account type you'll use."}
      </p>
    </>
  );
  const form = (
    <form onSubmit={submit} className="stack">
      {!isLogin && <label>Full name<input autoComplete="name" required value={name} onChange={e => setName(e.target.value)} /></label>}
      <label>{!isLogin && selectedRole === "teacher" ? "Institutional email" : "Email address"}<input type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} /></label>
      <label>Password<input type="password" minLength="8" autoComplete={isLogin ? "current-password" : "new-password"} required value={password} onChange={e => setPassword(e.target.value)} /></label>
      {!isLogin && selectedRole === "teacher" && <label>Confirm password<input type="password" minLength="8" autoComplete="new-password" required value={confirmPassword} onChange={e => setConfirmPassword(e.target.value)} /></label>}
      {error && <p className="error" role="alert">{error}</p>}
      {isLogin && errorCode === "EMAIL_NOT_VERIFIED" && (
        <div className="stack">
          <p className="muted">Verify your email before signing in. If the link expired, request another one.</p>
          <button type="button" className="secondary" disabled={resendBusy || !email} onClick={resend}>
            {resendBusy ? "Please wait…" : "Resend verification email"}
          </button>
          {resendMessage && <p role="status">{resendMessage}</p>}
        </div>
      )}
      {actualRole && (
        <div className="auth-mismatch-actions">
          <button type="button" className="secondary" onClick={() => navigate(`/login?role=${SLUG_FOR_ROLE[actualRole]}`)}>
            Go to the {ROLE_LABEL[actualRole]} sign-in
          </button>
          <button type="button" onClick={() => navigate("/choose-role?mode=login")}>Choose a different role</button>
        </div>
      )}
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

  if (verificationPending) {
    return (
      <main className="auth-wrap">
        <section className="auth-card" aria-live="polite">
          <div className="brand-mark">EG</div>
          <p className="eyebrow">EduGraph · Email verification</p>
          <h1>{registeredRole === "teacher" ? "Teacher registration submitted" : "Check your email"}</h1>
          {registeredRole === "teacher"
            ? <p className="muted">Your teacher account is awaiting administrator approval. Open the verification link sent to {email}; you can sign in after your email is verified and an administrator approves your account.</p>
            : <p className="muted">We created your student account. Open the verification link sent to {email}; you can sign in after verifying.</p>}
          <button type="button" className="secondary" disabled={resendBusy} onClick={resend}>{resendBusy ? "Please wait…" : "Resend verification email"}</button>
          {resendMessage && <p role="status">{resendMessage}</p>}
          {error && <p className="error" role="alert">{error}</p>}
          <p className="auth-switch"><button type="button" onClick={() => navigate(`/login?role=${SLUG_FOR_ROLE[registeredRole]}`)}>Go to sign in</button></p>
        </section>
      </main>
    );
  }

  if (!isLogin && selectedRole && selectedRole !== "student" && selectedRole !== "teacher") {
    const slug = SLUG_FOR_ROLE[selectedRole];
    return (
      <main className="auth-wrap">
        <section className="auth-card">
          <div className="brand-mark">EG</div>
          <p className="eyebrow">EduGraph · Skill intelligence</p>
          <h1>Create your {roleLabel} account</h1>
          <p className="muted">Administrator accounts are provisioned by your institution and cannot be self-registered.</p>
          <button type="button" className="secondary" onClick={() => navigate("/login?role=placement_admin")}>Go to administrator login</button>
          <div className="stack">
            <button type="button" className="primary" onClick={() => navigate("/register?role=student")}>Go to student registration</button>
            <button type="button" className="secondary" onClick={() => navigate(`/login?role=${slug}`)}>I already have an account</button>
          </div>
          <p className="auth-switch">Or <button type="button" onClick={() => navigate("/choose-role?mode=register")}>pick a different role</button> · <button type="button" onClick={onBack}>Back to home</button></p>
        </section>
      </main>
    );
  }

  if (!isLogin) {
    return (
      <main className="auth-wrap">
        <section className="auth-card">
          <div className="brand-mark">EG</div>
          <p className="eyebrow">EduGraph · Skill intelligence</p>
          <h1>Create your free account</h1>
          <p className="muted">Free forever · No credit card needed. Map your evidence to career skills and build a focused learning plan.</p>
          {rolePicker}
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
          <p className="auth-aside-quote">
            Connect your evidence, skills, and career goals in one learning workspace.
          </p>
        </div>
        <p className="auth-aside-foot">© 2026 EduGraph</p>
      </aside>

      <div className="auth-form-pane">
        <div className="auth-form-inner">
          <h1>Welcome back</h1>
          <p className="auth-switch">Don&apos;t have an account? <button type="button" onClick={switchMode}>Sign up free</button></p>
          {rolePicker}
          {form}
          <div className="auth-divider">or</div>
          {onBack && <button type="button" className="secondary" onClick={onBack}>Back to home</button>}
        </div>
      </div>
    </main>
  );
}


function VerifyEmailScreen({ token }) {
  const { verifyEmail, resendVerification } = useAuth();
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState("idle"), [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function verify() {
    if (!token) return;
    setBusy(true); setStatus("loading"); setMessage("");
    try {
      const result = await verifyEmail(token);
      setStatus("success"); setMessage(result.message || "Email verified. Only active and approved accounts can sign in.");
    } catch (error) {
      setStatus("error"); setMessage(error.message || "This verification link is invalid or expired.");
    } finally { setBusy(false); }
  }

  async function resend() {
    setBusy(true); setStatus("loading"); setMessage("");
    try {
      const result = await resendVerification(email);
      setStatus("sent"); setMessage(result.message || "If this account needs verification, an email will be sent shortly.");
    } catch (error) {
      setStatus("error"); setMessage(error.message || "Could not request a verification email.");
    } finally { setBusy(false); }
  }

  return (
    <main className="auth-wrap">
      <section className="auth-card" aria-live="polite">
        <div className="brand-mark">EG</div>
        <p className="eyebrow">EduGraph · Email verification</p>
        <h1>{status === "success" ? "Email verified" : "Verify your email"}</h1>
        {token && status === "idle" && <p className="muted">Confirm your email address to continue.</p>}
        {status === "loading" && <p className="muted">Please wait…</p>}
        {message && <p className={status === "error" ? "error" : "muted"} role={status === "error" ? "alert" : "status"}>{message}</p>}
        {token && status !== "success" && <button type="button" className="primary" disabled={busy} onClick={verify}>{busy ? "Please wait…" : "Verify email"}</button>}
        {(!token || status === "error") && status !== "loading" && (
          <div className="stack">
            <label>Email address<input type="email" autoComplete="email" value={email} onChange={event => setEmail(event.target.value)} /></label>
            <button type="button" className="secondary" disabled={busy || !email} onClick={resend}>Resend verification email</button>
          </div>
        )}
        {(status === "success" || status === "sent") && <button type="button" className="secondary" onClick={() => navigate("/login?role=student")}>Go to sign in</button>}
      </section>
    </main>
  );
}

/* Logged-out flow, URL-driven: `/` is the Figma Home page (the front door),
   `#/choose-role` is the Student / Teacher / Administrator selection every
   landing CTA funnels through, and `#/login` / `#/register` open the auth
   screen pre-labelled with the chosen role. Log-in CTAs open sign-in too,
   because every workspace call is authenticated — there is no anonymous mode. */
function LoggedOut({ route, onVerified, onFlow }) {
  const view = route.path[0] || "";
  const mode = route.query.get("mode") === "register" ? "register" : "login";
  if (view === "verify-email") return <VerifyEmailScreen token={route.query.get("token") || ""} />;
  if (view === "choose-role") return <RoleSelect mode={mode} />;
  if (view === "login" || view === "register") {
    return (
      <AuthScreen
        mode={view}
        selectedRole={normaliseRoleParam(route.query.get("role"))}
        onVerified={onVerified}
        onFlow={onFlow}
        onBack={() => navigate("/")}
      />
    );
  }
  const openRoles = chosen => navigate(`/choose-role?mode=${chosen}`);
  return (
    <div className="page">
      <header className="landing-header">
        <div className="landing-header-inner">
          <button type="button" className="brand" onClick={() => navigate("/")}>
            <span className="brand-mark">EG</span>
            <span className="brand-name">EduGraph</span>
          </button>
          <div className="landing-header-actions">
            <button type="button" className="secondary" onClick={() => openRoles("login")}>Log in</button>
            <button type="button" className="primary" onClick={() => openRoles("register")}>Get started</button>
          </div>
        </div>
      </header>
      <LandingPage onAuthAction={openRoles} onLogin={() => openRoles("login")} />
      <Footer onNavigate={() => openRoles("login")} />
    </div>
  );
}

/* Role selection: the step between the landing page and the auth form. Each
   option carries data-role so tests and deep links can target it directly. */
function RoleSelect({ mode }) {
  const isRegister = mode === "register";
  return (
    <main className="auth-wrap">
      <section className="auth-card role-select-card">
        <div className="brand-mark">EG</div>
        <p className="eyebrow">EduGraph · Skill intelligence</p>
        <h1>How do you use EduGraph?</h1>
        <p className="muted">Pick your role to open the right {isRegister ? "sign-up" : "sign-in"}.</p>
        <div className="role-options">
          {ROLE_PICKER.map(option => (
            <button
              key={option.role} type="button" className="role-option" data-role={option.slug}
              onClick={() => navigate(`/${isRegister ? "register" : "login"}?role=${option.slug}`)}
            >
              <b>{option.label}</b>
              <span>{option.blurb}</span>
            </button>
          ))}
        </div>
        <p className="auth-switch">
          {isRegister
            ? <>Already registered? <button type="button" onClick={() => navigate("/login")}>Sign in</button></>
            : <>New here? <button type="button" onClick={() => navigate("/register")}>Create an account</button></>}
          {" · "}<button type="button" onClick={() => navigate("/")}>Back to home</button>
        </p>
      </section>
    </main>
  );
}

/* Interstitial while GET /auth/me verifies a restored session (or while a
   signed-in visitor sits on an auth route until the guard re-routes them). */
function SessionScreen({ status = "Verifying your session…" }) {
  return (
    <main className="auth-wrap">
      <section className="auth-card">
        <div className="brand-mark">EG</div>
        <p className="eyebrow">EduGraph · Skill intelligence</p>
        <h1>Just a moment</h1>
        <p className="muted">{status} We check your role with the server before opening a workspace.</p>
      </section>
    </main>
  );
}

function SessionError({ message, onRetry, onSignOut }) {
  return (
    <main className="auth-wrap">
      <section className="auth-card">
        <div className="brand-mark">EG</div>
        <p className="eyebrow">EduGraph · Skill intelligence</p>
        <h1>Can&apos;t open your workspace</h1>
        <p className="muted">{message}</p>
        <div className="stack">
          <button type="button" className="primary" onClick={onRetry}>Try again</button>
          <button type="button" className="secondary" onClick={onSignOut}>Sign out</button>
        </div>
      </section>
    </main>
  );
}

function StudentProfile({ user, profile, targetCareer, onSave, onOpenOnboarding, busy }) {
  const [form, setForm] = useState({ university: "", degree: "", graduation_year: "" });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    setForm({
      university: profile?.university || "",
      degree: profile?.degree || "",
      graduation_year: profile?.graduation_year ?? "",
    });
    setError("");
    setNotice("");
  }, [profile]);

  const handleSubmit = async event => {
    event.preventDefault();
    setError(""); setNotice("");
    try {
      const graduationYear = form.graduation_year === "" || form.graduation_year === null
        ? null
        : Number(form.graduation_year);

      if (graduationYear !== null && (!Number.isInteger(graduationYear) || graduationYear < 1950 || graduationYear > 2100)) {
        setError("Enter a graduation year between 1950 and 2100.");
        return;
      }

      const payload = {
        university: form.university.trim() || null,
        degree: form.degree.trim() || null,
        graduation_year: graduationYear,
      };
      await onSave(payload);
      setNotice("Profile changes saved.");
    } catch (requestError) {
      setError(requestError.message || "Could not update your profile.");
    }
  };

  const completionPct = Math.min(
    100,
    Math.max(0, Number(profile?.profile_completion_pct ?? 0) || 0)
  );
  const completionRows = [
    { label: "Education", complete: !!profile?.has_education },
    { label: "Projects", complete: !!profile?.has_project },
    { label: "Skills", complete: !!profile?.has_skills },
    { label: "Target career", complete: !!profile?.has_target_career },
  ];

  return (
    <div className="profile-shell">
      <section className="panel profile-hero">
        <div className="profile-hero-meta">
          <span className="avatar profile-avatar" aria-hidden="true">{user?.full_name ? user.full_name.split(/\s+/).map(part => part[0]).slice(0, 2).join("").toUpperCase() : "ST"}</span>
          <div>
            <p className="eyebrow">Student profile</p>
            <h2>{user?.full_name || "Student"}</h2>
            <p className="muted">{user?.email || "Email not available"}</p>
          </div>
        </div>
        <div className="profile-hero-actions">
          <span className="badge tone-medium">Student</span>
          <button type="button" className="secondary" onClick={onOpenOnboarding}>Review onboarding</button>
        </div>
      </section>

      <div className="profile-layout">
        <section className="panel profile-summary">
          <h2>Profile overview</h2>
          <div className="profile-card-grid">
            <div><span className="field-label">Student ID</span><strong>{profile?.id ?? user?.id ?? "Not available"}</strong></div>
            <div><span className="field-label">Institution</span><strong>{profile?.university || "Not provided"}</strong></div>
            <div><span className="field-label">Department / course</span><strong>{profile?.degree || "Not provided"}</strong></div>
            <div><span className="field-label">Academic year</span><strong>{profile?.graduation_year ? `Graduating ${profile.graduation_year}` : "Not provided"}</strong></div>
            <div><span className="field-label">Target career</span><strong>{targetCareer?.name || "Not selected"}</strong></div>
            <div><span className="field-label">Profile completion</span><strong>{completionPct}%</strong></div>
          </div>
          <div className="completion-wrapper">
            <div className="completion-bar">
              <div className="completion-bar-fill" style={{ width: `${completionPct}%` }} />
            </div>
            <p className="muted small">{completionPct}% complete — based on education, projects, skills evidence, and the selected target career.</p>
          </div>
          <ul className="profile-status-list">
            {completionRows.map(item => (
              <li key={item.label} className={item.complete ? "is-complete" : "is-incomplete"}>
                <span aria-hidden="true">{item.complete ? "✓" : "•"}</span>
                <span>{item.label}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="panel profile-form-card">
          <h2>Edit profile</h2>
          <form className="form-grid" onSubmit={handleSubmit}>
            <label>Institution / university
              <input value={form.university} onChange={event => setForm(current => ({ ...current, university: event.target.value }))} placeholder="Your institution" />
            </label>
            <label>Department / course
              <input value={form.degree} onChange={event => setForm(current => ({ ...current, degree: event.target.value }))} placeholder="Program or discipline" />
            </label>
            <label>Academic year / graduation year
              <input type="number" min="1950" max="2100" value={form.graduation_year} onChange={event => setForm(current => ({ ...current, graduation_year: event.target.value }))} placeholder="2028" />
            </label>
            {error && <p className="error" role="alert">{error}</p>}
            {notice && <p className="success" role="status">{notice}</p>}
            <div className="form-actions">
              <button type="submit" className="primary" disabled={busy}>{busy ? "Saving…" : "Save changes"}</button>
              <button type="button" className="secondary" onClick={onOpenOnboarding}>Update onboarding details</button>
            </div>
          </form>
        </section>
      </div>
    </div>
  );
}

function App() {
  const { token, logout } = useAuth();
  const route = useHashRoute();
  const onAuthScreen = route.path[0] === "login" || route.path[0] === "register";
  const [section, setSection] = useState("Overview"), [profile, setProfile] = useState(null), [careers, setCareers] = useState([]);

  const [readiness, setReadiness] = useState(null), [skills, setSkills] = useState([]), [gaps, setGaps] = useState([]), [path, setPath] = useState([]);
  const [resources, setResources] = useState([]), [curriculumGaps, setCurriculumGaps] = useState([]), [progress, setProgress] = useState([]);
  const [graph, setGraph] = useState({ nodes: [], edges: [] }), [careerGaps, setCareerGaps] = useState({});
  const [candidates, setCandidates] = useState([]), [uploadedDocument, setUploadedDocument] = useState(null), [file, setFile] = useState(null);
  const [requirementCareer, setRequirementCareer] = useState(null), [requirementItems, setRequirementItems] = useState([]), [requirementBusy, setRequirementBusy] = useState(false), [_requirementGaps, _setRequirementGaps] = useState({});
  const [simResult, setSimResult] = useState(null), [gapFilter, setGapFilter] = useState("all");
  const [busy, setBusy] = useState(false), [error, setError] = useState(""), [notice, setNotice] = useState("");
  const [apiState, setApiState] = useState("checking"), [, setLoaded] = useState(false);
  const [me, setMe] = useState(null);
  const [meError, setMeError] = useState(""), [authFlow, setAuthFlow] = useState(false);
  const [profileStatus, setProfileStatus] = useState("idle"), [profileLoadError, setProfileLoadError] = useState("");
  const [profileReload, setProfileReload] = useState(0);
  const [staffDashboard, setStaffDashboard] = useState(null), [studentDashboard, setStudentDashboard] = useState(null);
  /* Verified identity: null until GET /auth/me answers, so no data effect,
     nav allowlist, or renderer runs off an unverified client-side claim. */
  const role = me?.role ?? null;
  const allowedSections = useMemo(() => SECTIONS_FOR_ROLE[role] || SECTIONS_FOR_ROLE.student, [role]);
  const careerRequests = useRef(new Set());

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
    return () => { active = false; };
  }, [token, role]);

  /* Onboarding completion is server-derived from saved profile, education,
     project, skill, and target-career records. No browser flag can bypass it. */
  useEffect(() => {
    if (!token || role !== "student") {
      setProfile(null);
      setProfileStatus("idle");
      setProfileLoadError("");
      return undefined;
    }
    let active = true;
    setProfileStatus("loading");
    setProfileLoadError("");
    getProfile().then(savedProfile => {
      if (!active) return;
      setProfile(savedProfile);
      setProfileStatus("ready");
    }).catch(loadError => {
      if (!active) return;
      setProfileLoadError(loadError.message || "Could not verify your onboarding progress.");
      setProfileStatus("error");
    });
    return () => { active = false; };
  }, [token, role, profileReload]);

  /* Staff data loads stay role-scoped so a teacher/admin sign-in never calls the
     student endpoints that would answer 403. */
  const loadStaffData = useCallback(() => {
    if (role === "teacher") return request("/teacher/dashboard").then(data => { setStaffDashboard(data); setApiState("online"); });
    if (role === "placement_admin") return request("/admin/analytics/dashboard").then(data => { setStaffDashboard(data); setApiState("online"); });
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
    const results = await Promise.allSettled([request("/student/dashboard"), getReadiness(), getSkills(), getRecommendations(), getProgress()]);
    if (results[0].status === "fulfilled") setStudentDashboard(results[0].value);
    if (results[1].status === "fulfilled") setReadiness(results[1].value);
    if (results[2].status === "fulfilled") setSkills(results[2].value);
    if (results[3].status === "fulfilled") setResources(results[3].value);
    if (results[4].status === "fulfilled") setProgress(results[4].value);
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

  /* Session verification: every signed-in render waits for GET /auth/me, the
     endpoint FastAPI re-authorizes against the persisted role. While an
     AuthScreen submit is in flight (authFlow) that screen runs the same check
     itself, so the two never race and a role mismatch can show its message
     before any redirect fires. */
  const needsSessionCheck = Boolean(token) && !me && !meError && !authFlow;
  useEffect(() => {
    if (!needsSessionCheck) return;
    let active = true;
    getMe()
      .then(m => { if (active) setMe(m); })
      .catch(e => {
        if (!active) return;
        if (e.status === 401 || e.code === "EMAIL_NOT_VERIFIED") {
          setMe(null); // the API client already ended invalid/blocked sessions
          setMeError("");
        }
        else setMeError(e.message);
      });
    return () => { active = false; };
  }, [needsSessionCheck]);
  useEffect(() => { if (!token) { setMe(null); setMeError(""); } }, [token]);
  useEffect(() => { if (!onAuthScreen) setAuthFlow(false); }, [onAuthScreen]);

  /* Route guards replace (never push) so Back cannot oscillate. Students must
     have backend-confirmed onboarding completion before opening the dashboard. */
  const homeRoute = me ? `/dashboard/${SLUG_FOR_ROLE[me.role] || "student"}` : null;
  const dashboardRoute = route.path[0] === "dashboard" && route.path[1] === SLUG_FOR_ROLE[me?.role];
  const onboardingRoute = route.path[0] === "onboarding";
  const studentIncomplete = role === "student" && profileStatus === "ready" && profile?.onboarding_complete !== true;
  let redirectTarget = null;
  if (!token) redirectTarget = route.path[0] && !LOGGED_OUT_PATHS.has(route.path[0]) ? "/" : null;
  else if (me && !authFlow) {
    if (role === "student") {
      if (profileStatus === "ready" && studentIncomplete && !onboardingRoute) redirectTarget = "/onboarding";
      else if (profileStatus === "ready" && !studentIncomplete && !dashboardRoute && !onboardingRoute) redirectTarget = homeRoute;
    } else if (!dashboardRoute) redirectTarget = homeRoute;
  }
  useEffect(() => { if (redirectTarget) navigate(redirectTarget, { replace: true }); }, [redirectTarget]);

  async function chooseCareer(id) {
    setBusy(true); setError("");
    try {
      const saved = await updateProfile({ target_career_id: id });
      setProfile(saved); setNotice("Career target updated.");
      /* Auto-open requirements with gap analysis after selecting a career */
      setRequirementCareer(careers.find(c => c.id === id) || null);
      setRequirementBusy(true);
      const result = await analyzeCareerGap(id);
      setRequirementItems(result.items || []);
      _setRequirementGaps(current => ({ ...current, [id]: result.items || [] }));
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function saveStudentProfile(values) {
    setBusy(true); setError("");
    try {
      const saved = await updateProfile(values);
      setProfile(saved);
      setNotice("Profile updated.");
      return saved;
    } catch (error) {
      setError(error.message);
      throw error;
    } finally {
      setBusy(false);
    }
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
      if (result.job?.status !== "completed") {
        throw new Error(result.job?.error_message || "The resume could not be read. Try a text-based PDF or DOCX file.");
      }
      setUploadedDocument(result.id);
      const found = await extractSkills({ document_id: result.id });
      setCandidates(found);
      setNotice(found.length
        ? `Resume processed. Review ${found.length} suggested skills before adding them.`
        : "Resume text was read, but no skills matched the catalog. Check that the resume names skills explicitly and that the skill catalog is populated.");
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
  const staffGreeting = me?.full_name?.trim()
    ? `${greeting()}, ${me.full_name.trim().split(/\s+/)[0]}`
    : greeting();
  const targetCareer = careers.find(career => career.id === Number(profile?.target_career_id)) || null;
  const proficiencyById = useMemo(() => Object.fromEntries(skills.map(skill => [skill.skill_id, skill.proficiency])), [skills]);
  /* prefer the on-demand gap analysis, but fall back to the readiness payload
     that always loads on sign-in so the dashboard works before a visit to the
     Skill Gap page. */
  const gapItems = gaps.length ? gaps : (readiness?.gaps || []);
  const isMet = (prof, tgt) => {
    const obs = Math.max(0, Math.min(1, Number(prof || 0)));
    const tt = Math.max(0, Math.min(1, Number(tgt || 0)));
    return tt === 0 ? true : obs >= tt;
  };
  const openGaps = gapItems.filter(gap => !isMet(gap.proficiency, gap.target_proficiency));
  const metGaps = gapItems.filter(gap => isMet(gap.proficiency, gap.target_proficiency));
  const filteredGaps = gapFilter === "met" ? metGaps : gapFilter === "open" ? openGaps : gapItems;
  if (!token) return <LoggedOut route={route} onVerified={setMe} onFlow={setAuthFlow} />;
  /* A submit in flight owns the auth screen: the token it just stored must not
     remount the form (the mismatch message lives there), so LoggedOut stays up
     until AuthScreen routes to the dashboard or logs the session back out. */
  if (onAuthScreen && authFlow) return <LoggedOut route={route} onVerified={setMe} onFlow={setAuthFlow} />;
  if (meError) return <SessionError message={meError} onRetry={() => setMeError("")} onSignOut={logout} />;
  if (role === "student" && profileStatus !== "ready" && profileStatus !== "error") return <SessionScreen status="Checking your saved onboarding progress…" />;
  if (role === "student" && profileStatus === "error") return <SessionError message={`We could not verify onboarding completion: ${profileLoadError}`} onRetry={() => setProfileReload(value => value + 1)} onSignOut={logout} />;
  /* Verified session, but the URL still points at an auth route (or a wrong
     dashboard): hold here — the redirect effect above rewrites it. */
  if (!me || onAuthScreen) return <SessionScreen />;
  if (role === "student" && onboardingRoute) return <StudentOnboarding
    initialStep={route.query.get("step") || "education"}
    onProfileChange={setProfile}
    onSignOut={logout}
  />;
  if (studentIncomplete || (role === "student" && !dashboardRoute)) return <SessionScreen status="Opening the required student setup…" />;
  if (role !== "student" && !dashboardRoute) return <SessionScreen status="Opening your role workspace…" />;

  const [heading, headingCopy] = PAGE_HEAD[section] || [section, ""];

  return (
    <div className="page">
      <TopNav
        active={NAV_FOR_SECTION[section] || ""}
        items={NAV_FOR_ROLE[role] || NAV_FOR_ROLE.student}
        onNavigate={go}
        user={{
          name: me?.full_name || (isStudent ? "Student account" : humanize(role)),
          role: me?.role || role,
        }}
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

        {isStudent && section === "Overview" && <StudentDashboard data={studentDashboard} careerName={studentDashboard?.career?.name || targetCareer?.name} skills={skills} readiness={readiness} gaps={openGaps} progress={progress} resources={resources} greeting={greeting()} onNavigate={go}/>}

        {isStudent && section === "Profile" && (
          <StudentProfile
            user={me}
            profile={profile}
            targetCareer={targetCareer}
            onSave={saveStudentProfile}
            onOpenOnboarding={() => navigate("/onboarding")}
            busy={busy}
          />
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

        {isStudent && section === "AI Coach" && <AiCoachPanel />}

        {isStudent && section === "Assessments" && <StudentAssessments />}
        {isStudent && section === "Classrooms" && <EnrollmentPanel mode="student" />}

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

        {role === "teacher" && section === "Teacher dashboard" && <TeacherDashboard data={staffDashboard} greeting={staffGreeting} onNavigate={go}/>}

        {role === "teacher" && section === "Teacher students" && (
          <Panel title="Students in your classrooms" intro="Readiness and top gaps come from each student's own evidence; your notes stay between you and the student.">
            <TeacherStudents />
          </Panel>
        )}

        {role === "teacher" && section === "Teacher assessments" && <TeacherAssessments onRefresh={refresh}/>}
        {role === "teacher" && section === "Enrollment requests" && <EnrollmentPanel mode="teacher" />}

        {role === "placement_admin" && section === "Admin dashboard" && <AdminDashboard data={staffDashboard} greeting={staffGreeting} apiState={apiState}/>}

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
      {notice && <p className="success-text" role="status">{notice}</p>}
      <div className="list">
        {rows.map(row => (
          <div className="list-row" key={row.student_id}>
            <b>{row.full_name}</b>
            <span>{row.readiness}% ready</span>
            <span>{formatCount("top gap", row.top_gaps?.length ?? 0)}</span>
            <button type="button" className="secondary" onClick={() => openStudent(row.student_id)}>View</button>
          </div>
        ))}
        {!rows.length && <Empty>No students are assigned to your classroom yet.</Empty>}
      </div>
      {selected && (
        <div className="teacher-detail">
          <h3>{selected.full_name} · {selected.readiness?.score ?? selected.readiness ?? 0}% readiness</h3>
          <p className="muted">{formatCount("gap", selected.gaps?.length ?? 0)} in the current readiness review.</p>
          <GapList items={selected.gaps} />
          <form className="inline-form" onSubmit={addNote}>
            <label>Guidance note<input value={note} onChange={e => setNote(e.target.value)} maxLength="10000" required /></label>
            <button type="submit" className="primary">Save note</button>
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
      <p className="muted">{overview ? (overview.total_students == null ? "Suppressed for privacy" : `${overview.total_students} student profiles`) : "Loading student count…"}. Career detail is shown only when every cohort meets the five-student threshold.</p>
      <div className="career-grid">
        {rows.map(row => (
          <article className="career-card" key={row.career_id}>
            <h3>{row.career_name}</h3>
            <p>{row.target_student_count} target students · {row.average_readiness}% average readiness</p>
            <small>Common gaps: {row.common_missing_skills.map(skill => skill.skill_name).join(", ") || "none"}</small>
          </article>
        ))}
      </div>
      {!rows.length && <p className="muted">Career analytics are unavailable when a cohort has fewer than five students.</p>}
    </>
  );
}

export default function RootApp() {
  return <AuthProvider><App /></AuthProvider>;
}
