import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import TeacherDashboard from "../components/dashboard/TeacherDashboard";
import TeacherAssessments from "../components/assessments/TeacherAssessments";

const api = vi.hoisted(() => ({
  getTeacherAssessments: vi.fn(),
  getSkillGraph: vi.fn(),
  request: vi.fn(),
}));

vi.mock("../services/assessmentApi", () => ({
  addQuestion: vi.fn(),
  createAssessment: vi.fn(),
  deleteQuestion: vi.fn(),
  getAssessmentResults: vi.fn(),
  getTeacherAssessment: vi.fn(),
  getTeacherAssessments: api.getTeacherAssessments,
  getTeacherAttemptEvents: vi.fn(),
  overrideAttempt: vi.fn(),
  publishAssessment: vi.fn(),
  unpublishAssessment: vi.fn(),
}));
vi.mock("../services/graphApi", () => ({ getSkillGraph: api.getSkillGraph }));
vi.mock("../services/api", () => ({ request: api.request }));

beforeEach(() => {
  vi.clearAllMocks();
  api.getTeacherAssessments.mockResolvedValue([]);
  api.getSkillGraph.mockResolvedValue({ nodes: [] });
  api.request.mockResolvedValue([{ classroom_id: 1, name: "Demo Classroom", student_count: 1 }]);
});

describe("teacher dashboard student-count labels", () => {
  it("uses singular labels for one student in classroom and skill summaries", () => {
    render(
      <TeacherDashboard
        data={{
          classrooms: [{ classroom_id: 1, name: "Demo Classroom", student_count: 1 }],
          student_count: 1,
          skill_signals: [{ skill_name: "Python", student_count: 1, average_proficiency: 80 }],
          common_gaps: [{ skill_name: "SQL", student_count: 1 }],
          assessment_summary: { assessments: [] },
        }}
        greeting="Hello"
        onNavigate={vi.fn()}
      />,
    );

    expect(screen.getByText("1 student")).toBeInTheDocument();
    expect(screen.getByText("1 student · 80% average proficiency")).toBeInTheDocument();
    expect(screen.getByText("1 student below target")).toBeInTheDocument();
    expect(screen.queryByText(/1 students/)).not.toBeInTheDocument();
  });

  it("uses a singular label for a one-student assessment classroom", async () => {
    render(<TeacherAssessments />);
    fireEvent.click(screen.getByRole("button", { name: "New assessment" }));

    expect(await screen.findByRole("option", { name: "Demo Classroom (1 student)" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Demo Classroom (1 students)" })).not.toBeInTheDocument();
  });
});
