import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import AdminDashboard from "../components/dashboard/AdminDashboard";

const api = vi.hoisted(() => ({
  getPendingTeachers: vi.fn(),
  getApprovedTeachers: vi.fn(),
  approveTeacher: vi.fn(),
  rejectTeacher: vi.fn(),
  suspendTeacher: vi.fn(),
}));

vi.mock("../services/teacherAdminApi", () => api);

const pendingTeacher = {
  id: 21,
  full_name: "New Teacher",
  email: "new@university.example",
  created_at: "2026-11-13T10:00:00Z",
  approval_status: "pending",
  approval_reviewed_at: null,
  is_active: true,
};
const approvedTeacher = {
  ...pendingTeacher,
  id: 22,
  full_name: "Approved Teacher",
  email: "approved@university.example",
  approval_status: "approved",
  is_active: true,
};

beforeEach(() => {
  vi.clearAllMocks();
  api.getPendingTeachers.mockResolvedValue([pendingTeacher]);
  api.getApprovedTeachers.mockResolvedValue([approvedTeacher]);
  api.approveTeacher.mockResolvedValue({ ...pendingTeacher, approval_status: "approved" });
  api.rejectTeacher.mockResolvedValue({ ...pendingTeacher, approval_status: "rejected" });
  api.suspendTeacher.mockResolvedValue({ ...approvedTeacher, is_active: false });
});

describe("admin teacher account management", () => {
  it("shows loading, insufficient-data, and no-activity states distinctly", () => {
    const { rerender } = render(<AdminDashboard data={null} greeting="Hello" apiState="checking" />);
    expect(screen.getAllByText("Loading…").length).toBeGreaterThan(0);
    expect(screen.getByText("Loading learning activity…")).toBeInTheDocument();

    rerender(<AdminDashboard
      data={{
        total_students: null,
        pending_enrollment_requests: 0,
        assessment_summary: { graded_student_count: null, average_percentage: null },
        learning_activity: { students_with_activity: null },
      }}
      greeting="Hello"
    />);
    expect(screen.getAllByText("Not enough data yet").length).toBeGreaterThan(0);
    expect(screen.queryByText("No learning activity recorded yet.")).not.toBeInTheDocument();
    expect(screen.queryByText("Suppressed for privacy")).not.toBeInTheDocument();

    rerender(<AdminDashboard
      data={{
        total_students: null,
        pending_enrollment_requests: 0,
        assessment_summary: { graded_student_count: null, average_percentage: null },
        learning_activity: { students_with_activity: 0 },
      }}
      greeting="Hello"
    />);
    expect(screen.getAllByText(/No learning activity recorded yet/).length).toBeGreaterThan(0);
  });

  it("lists teacher details and supports approve, reject, and suspend actions", async () => {
    render(<AdminDashboard data={{}} greeting="Hello" />);
    fireEvent.click(screen.getByRole("button", { name: "Teacher Accounts" }));

    expect(await screen.findByText("new@university.example")).toBeInTheDocument();
    expect(screen.getByText("approved@university.example")).toBeInTheDocument();
    expect(screen.getByText(/Registered/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(api.approveTeacher).toHaveBeenCalledWith(21));
    expect(await screen.findByText("Teacher approved.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Reject" }));
    await waitFor(() => expect(api.rejectTeacher).toHaveBeenCalledWith(21));
    fireEvent.click(screen.getByRole("button", { name: "Suspend" }));
    await waitFor(() => expect(api.suspendTeacher).toHaveBeenCalledWith(22));
  });

  it("filters teacher accounts by pending, approved, and all", async () => {
    render(<AdminDashboard data={{}} greeting="Hello" />);
    fireEvent.click(screen.getByRole("button", { name: "Teacher Accounts" }));

    expect(await screen.findByText("new@university.example")).toBeInTheDocument();
    expect(screen.getByText("approved@university.example")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Pending" }));
    expect(screen.getByText("new@university.example")).toBeInTheDocument();
    expect(screen.queryByText("approved@university.example")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Approved" }));
    expect(screen.queryByText("new@university.example")).not.toBeInTheDocument();
    expect(screen.getByText("approved@university.example")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "All" }));
    expect(screen.getByText("new@university.example")).toBeInTheDocument();
    expect(screen.getByText("approved@university.example")).toBeInTheDocument();
  });

  it("reports teacher-account loading failures", async () => {
    api.getPendingTeachers.mockRejectedValue(new Error("Admin access required"));
    render(<AdminDashboard data={{}} greeting="Hello" />);
    fireEvent.click(screen.getByRole("button", { name: "Teacher Accounts" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Admin access required");
  });
});
