import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import App from "../App";
import StudentOnboarding from "../components/onboarding/StudentOnboarding";

const api = vi.hoisted(() => ({
  getMe: vi.fn(), login: vi.fn(), register: vi.fn(), registerTeacher: vi.fn(), verifyEmail: vi.fn(), resendVerification: vi.fn(), getProfile: vi.fn(), updateProfile: vi.fn(),
  getEducation: vi.fn(), saveEducation: vi.fn(), getProjects: vi.fn(), saveProject: vi.fn(),
  uploadResume: vi.fn(), getSkills: vi.fn(), getSkillCatalog: vi.fn(), extractSkills: vi.fn(),
  commitSkills: vi.fn(), claimSkills: vi.fn(), getCareers: vi.fn(), analyzeCareerGap: vi.fn(),
  getReadiness: vi.fn(), request: vi.fn(),
}));

vi.mock("../services/authApi", () => ({
  getMe: api.getMe, login: api.login, register: api.register, registerTeacher: api.registerTeacher,
  verifyEmail: api.verifyEmail, resendVerification: api.resendVerification,
}));
vi.mock("../services/profileApi", () => ({
  getProfile: api.getProfile, updateProfile: api.updateProfile, getEducation: api.getEducation,
  saveEducation: api.saveEducation, getProjects: api.getProjects, saveProject: api.saveProject,
  uploadResume: api.uploadResume,
}));
vi.mock("../services/skillApi", () => ({
  getSkills: api.getSkills, getSkillCatalog: api.getSkillCatalog, extractSkills: api.extractSkills,
  commitSkills: api.commitSkills, claimSkills: api.claimSkills,
}));
vi.mock("../services/careerApi", () => ({ getCareers: api.getCareers }));
vi.mock("../services/learningApi", () => ({
  analyzeCareerGap: api.analyzeCareerGap, getReadiness: api.getReadiness,
  getCurriculumGaps: vi.fn().mockResolvedValue({ gaps: [] }), getLearningPath: vi.fn().mockResolvedValue({ steps: [] }),
  getProgress: vi.fn().mockResolvedValue([]), simulateWhatIf: vi.fn(), startProgress: vi.fn(), updateProgress: vi.fn(),
}));
vi.mock("../services/graphApi", () => ({ getSkillGraph: vi.fn().mockResolvedValue({ nodes: [], edges: [] }) }));
vi.mock("../services/recommendationApi", () => ({ getRecommendations: vi.fn().mockResolvedValue([]) }));
vi.mock("../services/api", () => ({
  getToken: () => localStorage.getItem("edugraph.access_token"),
  setToken: token => token ? localStorage.setItem("edugraph.access_token", token) : localStorage.removeItem("edugraph.access_token"),
  setUnauthorizedHandler: vi.fn(), request: api.request,
}));
vi.mock("../components/dashboard/StudentDashboard", () => ({ default: () => <p>Student dashboard test view</p> }));
vi.mock("../components/dashboard/TeacherDashboard", () => ({ default: () => <p>Teacher dashboard test view</p> }));
vi.mock("../components/dashboard/AdminDashboard", () => ({ default: () => <p>Admin dashboard test view</p> }));

const incomplete = () => ({ onboarding_complete: false, has_education: false, has_project: false, has_skills: false, has_target_career: false, profile_completion_pct: 0 });
const complete = () => ({ onboarding_complete: true, has_education: true, has_project: true, has_skills: true, has_target_career: true, target_career_id: 9, profile_completion_pct: 100 });

function seedSignedIn(role = "student", profile = incomplete(), path = "/dashboard/student") {
  localStorage.setItem("edugraph.access_token", "test-token");
  window.location.hash = `#${path}`;
  api.getMe.mockResolvedValue({ id: 4, role, full_name: "Test User" });
  api.getProfile.mockResolvedValue(profile);
  api.getCareers.mockResolvedValue([{ id: 9, name: "Data Analyst" }]);
  api.getEducation.mockResolvedValue([]);
  api.getProjects.mockResolvedValue([]);
  api.getSkills.mockResolvedValue([]);
  api.getSkillCatalog.mockResolvedValue([]);
  api.getReadiness.mockResolvedValue({ status: "developing", score: 73, gaps: [] });
  api.request.mockResolvedValue({});
}

beforeEach(() => {
  vi.clearAllMocks();
  api.getEducation.mockResolvedValue([]);
  api.getProjects.mockResolvedValue([]);
  api.getSkills.mockResolvedValue([]);
  api.getSkillCatalog.mockResolvedValue([]);
  api.getCareers.mockResolvedValue([]);
  api.updateProfile.mockResolvedValue(incomplete());
  api.saveEducation.mockResolvedValue({ id: 1 });
  api.saveProject.mockResolvedValue({ id: 1 });
  api.getProfile.mockResolvedValue(incomplete());
  api.analyzeCareerGap.mockResolvedValue({ items: [] });
  api.getReadiness.mockResolvedValue({ status: "developing", score: 0, gaps: [] });
});

describe("persisted student onboarding and role routing", () => {
  it("routes an authenticated incomplete student from a dashboard URL to onboarding", async () => {
    seedSignedIn();
    render(<App />);
    expect(await screen.findByText("First-time student setup")).toBeInTheDocument();
    await waitFor(() => expect(window.location.hash).toContain("/onboarding"));
    expect(api.getProfile).toHaveBeenCalled();
  });

  it("lets a backend-complete student open the normal dashboard", async () => {
    seedSignedIn("student", complete());
    render(<App />);
    expect(await screen.findByText("Student dashboard test view")).toBeInTheDocument();
  });

  it.each([
    ["teacher", "/dashboard/teacher", "Teacher dashboard test view"],
    ["placement_admin", "/dashboard/admin", "Admin dashboard test view"],
  ])("keeps %s in its role workspace without student onboarding", async (role, path, expected) => {
    seedSignedIn(role, incomplete(), path);
    render(<App />);
    expect(await screen.findByText(expected)).toBeInTheDocument();
    expect(screen.queryByText("First-time student setup")).not.toBeInTheDocument();
    expect(api.getProfile).not.toHaveBeenCalled();
  });

  it("rechecks backend completion after the app is reinitialized with the same token", async () => {
    seedSignedIn("student", incomplete());
    const first = render(<App />);
    expect(await screen.findByText("First-time student setup")).toBeInTheDocument();
    first.unmount();
    const callsBeforeRestart = api.getProfile.mock.calls.length;
    api.getProfile.mockResolvedValueOnce(complete());
    window.location.hash = "#/dashboard/student";
    render(<App />);
    expect(await screen.findByText("Student dashboard test view")).toBeInTheDocument();
    expect(api.getProfile).toHaveBeenCalledTimes(callsBeforeRestart + 1);
    expect(localStorage.getItem("edugraph.access_token")).toBe("test-token");
  });
});

describe("student profile page", () => {
  it("shows a dedicated profile and saves profile edits with the existing API", async () => {
    const profile = {
      id: 12,
      user_id: 4,
      university: "Northwestern University",
      degree: "Computer Science",
      graduation_year: 2028,
      has_education: true,
      has_project: false,
      has_skills: true,
      has_target_career: true,
      target_career_id: 9,
      onboarding_complete: true,
      profile_completion_pct: 80,
    };
    seedSignedIn("student", profile, "/dashboard/student");
    render(<App />);

    fireEvent.click((await screen.findAllByRole("button", { name: "Profile" }))[0]);
    expect(await screen.findByText("Student profile")).toBeInTheDocument();
    expect(screen.getByText("Northwestern University")).toBeInTheDocument();
    expect(screen.getByText("Computer Science")).toBeInTheDocument();
    expect(screen.getByText("80%")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Institution / university"), { target: { value: "City College" } });
    fireEvent.change(screen.getByLabelText("Department / course"), { target: { value: "Data Science" } });
    fireEvent.change(screen.getByLabelText("Academic year / graduation year"), { target: { value: "2029" } });
    api.updateProfile.mockResolvedValue({ ...profile, university: "City College", degree: "Data Science", graduation_year: 2029, profile_completion_pct: 90 });

    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => expect(api.updateProfile).toHaveBeenCalledWith({ university: "City College", degree: "Data Science", graduation_year: 2029 }));
    expect(await screen.findByText("Profile changes saved.")).toBeInTheDocument();
  });

  it("shows a clear log-out action that clears the session", async () => {
    seedSignedIn("student", complete(), "/dashboard/student");
    render(<App />);

    expect(await screen.findByRole("button", { name: /log out/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /log out/i }));

    await waitFor(() => expect(localStorage.getItem("edugraph.access_token")).toBeNull());
    expect(window.location.hash).toContain("/");
  });
});

describe("email verification interface", () => {
  it("registers without creating a local session and asks the student to verify", async () => {
    window.location.hash = "#/register?role=student";
    api.register.mockResolvedValue({ verification_required: true });
    render(<App />);
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "New Student" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "new@example.test" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "secure-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("heading", { name: "Check your email" })).toBeInTheDocument();
    expect(api.getMe).not.toHaveBeenCalled();
    expect(localStorage.getItem("edugraph.access_token")).toBeNull();
  });

  it("verifies the token from the link without establishing a session", async () => {
    window.location.hash = "#/verify-email?token=opaque-test-token";
    api.verifyEmail.mockResolvedValue({ message: "Email verified. Only active and approved accounts can sign in." });
    render(<App />);
    expect(screen.getByText("Confirm your email address to continue.")).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", { name: "Verify email" }));
    expect(await screen.findByRole("heading", { name: "Email verified" })).toBeInTheDocument();
    expect(await screen.findByRole("status")).toHaveTextContent("Only active and approved accounts can sign in");
    expect(api.verifyEmail).toHaveBeenCalledWith("opaque-test-token");
    expect(localStorage.getItem("edugraph.access_token")).toBeNull();
  });

  it("offers resend after the backend rejects an unverified login", async () => {
    window.location.hash = "#/login?role=student";
    const unverified = Object.assign(new Error("Verify your email before signing in"), { code: "EMAIL_NOT_VERIFIED" });
    api.login.mockRejectedValue(unverified);
    api.resendVerification.mockResolvedValue({ message: "If this account needs verification, an email will be sent shortly." });
    render(<App />);
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "new@example.test" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "secure-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    fireEvent.click(await screen.findByRole("button", { name: "Resend verification email" }));
    expect(await screen.findByRole("status")).toHaveTextContent("If this account needs verification");
    expect(api.resendVerification).toHaveBeenCalledWith("new@example.test");
    expect(localStorage.getItem("edugraph.access_token")).toBeNull();
  });

  it("submits a separate teacher application and shows the pending approval confirmation", async () => {
    window.location.hash = "#/register?role=teacher";
    api.registerTeacher.mockResolvedValue({ approval_status: "pending", verification_required: true });
    render(<App />);
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Applicant Teacher" } });
    fireEvent.change(screen.getByLabelText("Institutional email"), { target: { value: "teacher@university.example" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "secure-password" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "secure-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByRole("heading", { name: "Teacher registration submitted" })).toBeInTheDocument();
    expect(screen.getByText(/awaiting administrator approval/i)).toBeInTheDocument();
    expect(api.registerTeacher).toHaveBeenCalledWith(
      "teacher@university.example",
      "secure-password",
      "Applicant Teacher",
      "secure-password",
    );
    expect(api.register).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Go to sign in" }));
    expect(window.location.hash).toContain("/login?role=teacher");
    await waitFor(() => expect(screen.getByRole("button", { name: "Teacher" })).toHaveAttribute("aria-pressed", "true"));
  });
});

describe("onboarding step behavior", () => {
  it("opens the education step from the education navigation action", async () => {
    api.getProfile.mockResolvedValue(incomplete());
    render(<StudentOnboarding initialStep="project" onProfileChange={vi.fn()} onSignOut={vi.fn()} />);
    fireEvent.click(within(await screen.findByRole("navigation", { name: "Onboarding steps" })).getByRole("button", { name: /Education/ }));
    expect(await screen.findByRole("heading", { name: "Education and profile" })).toBeInTheDocument();
    expect(window.location.hash).toContain("step=education");
  });

  it("shows a save error and leaves education incomplete when the API rejects the save", async () => {
    api.updateProfile.mockRejectedValue(new Error("Profile save failed"));
    render(<StudentOnboarding onProfileChange={vi.fn()} onSignOut={vi.fn()} />);
    fireEvent.change(await screen.findByLabelText("University / institution"), { target: { value: "Example University" } });
    fireEvent.change(screen.getByLabelText("Education record institution"), { target: { value: "Example University" } });
    fireEvent.click(screen.getByRole("button", { name: "Save education" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Profile save failed");
    expect(screen.getByText(/^0 of 4 steps complete/)).toBeInTheDocument();
    expect(screen.getByText("This step is still incomplete.")).toBeInTheDocument();
    expect(screen.queryByText("Education and profile information saved.")).not.toBeInTheDocument();
  });

  it("renders readiness and gap-analysis results returned by the APIs", async () => {
    api.getProfile.mockResolvedValue({ ...incomplete(), has_target_career: true, target_career_id: 9 });
    api.getCareers.mockResolvedValue([{ id: 9, name: "Data Analyst" }]);
    api.analyzeCareerGap.mockResolvedValue({ items: [{ bucket: "strong" }, { bucket: "missing" }] });
    api.getReadiness.mockResolvedValue({ status: "developing", score: 73 });
    render(<StudentOnboarding initialStep="career" onProfileChange={vi.fn()} onSignOut={vi.fn()} />);
    expect(await screen.findByText("Readiness: developing · 73%")).toBeInTheDocument();
    expect(screen.getByText("2 career requirements analyzed; 1 need more evidence.")).toBeInTheDocument();
  });

  it("keeps resume suggestions in review until the student explicitly saves them", async () => {
    api.uploadResume.mockResolvedValue({ id: 31, job: { status: "completed" } });
    api.extractSkills.mockResolvedValue([{ skill_id: 5, skill_name: "Python", matched_text: "Python projects", match_type: "keyword" }]);
    render(<StudentOnboarding initialStep="skills" onProfileChange={vi.fn()} onSignOut={vi.fn()} />);
    const file = new File(["resume"], "resume.pdf", { type: "application/pdf" });
    fireEvent.change(await screen.findByLabelText("Resume (PDF or DOCX)"), { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: "Upload and review suggestions" }));
    expect(await screen.findByRole("heading", { name: "Review resume suggestions" })).toBeInTheDocument();
    expect(screen.getByText(/preliminary evidence, not verified mastery/i)).toBeInTheDocument();
    expect(screen.getByText(/Python projects/)).toBeInTheDocument();
    expect(api.commitSkills).not.toHaveBeenCalled();
    expect(screen.getByText(/^0 of 4 steps complete/)).toBeInTheDocument();
  });

  it("shows document extraction failures instead of trying skill matching", async () => {
    api.uploadResume.mockResolvedValue({
      id: 31,
      job: { status: "failed", error_message: "No extractable text found; this may be a scanned-image document" },
    });
    render(<StudentOnboarding initialStep="skills" onProfileChange={vi.fn()} onSignOut={vi.fn()} />);
    const file = new File(["resume"], "resume.pdf", { type: "application/pdf" });
    fireEvent.change(await screen.findByLabelText("Resume (PDF or DOCX)"), { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: "Upload and review suggestions" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No extractable text found");
    expect(api.extractSkills).not.toHaveBeenCalled();
  });
});
