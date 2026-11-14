import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import StudentDashboard from "../components/dashboard/StudentDashboard";

describe("student dashboard empty evidence state", () => {
  it("does not present unmeasured readiness as zero gaps or ask for an already-set target", () => {
    render(
      <StudentDashboard
        data={{
          readiness: { score: 0, status: "not_enough_evidence", gaps: [] },
          gaps: [],
        }}
        careerName="Analytics Engineer"
        skills={[]}
        readiness={{ score: 0, status: "not_enough_evidence", gaps: [] }}
        progress={[]}
        resources={[]}
        greeting="Good morning"
        onNavigate={vi.fn()}
      />,
    );

    expect(screen.getByLabelText("Career readiness unavailable")).toBeInTheDocument();
    expect(screen.getByText("Not Enough Evidence")).toBeInTheDocument();
    expect(within(screen.getByText("Gaps found").parentElement).getByText("—")).toBeInTheDocument();
    expect(screen.getByText("Add supporting evidence to get a next skill recommendation for Analytics Engineer.")).toBeInTheDocument();
    expect(screen.getByText("Add supporting evidence to measure skill gaps for Analytics Engineer.")).toBeInTheDocument();
  });
});
