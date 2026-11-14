import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import LandingPage from "../components/landing/LandingPage";

describe("public landing page", () => {
  it("labels the preview as sample data and avoids unsupported social-proof claims", () => {
    render(<LandingPage onLogin={vi.fn()} onAuthAction={vi.fn()} />);

    expect(screen.getByText("Illustrative example · sample data")).toBeInTheDocument();
    expect(screen.getByText("Example only — not a real student profile")).toBeInTheDocument();
    expect(screen.queryByText(/14,200|4\.8\/5|320|89 career/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/\bMIT\b|\bStanford\b|\bGoogle\b|Aisha Singh|GitHub|Recommended for you/i)).not.toBeInTheDocument();
    expect(screen.getByText(/matches learning resources to the skills/i)).toBeInTheDocument();
  });

  it("sends login and registration calls to their matching flows", () => {
    const onLogin = vi.fn();
    const onAuthAction = vi.fn();
    render(<LandingPage onLogin={onLogin} onAuthAction={onAuthAction} />);

    for (const button of screen.getAllByRole("button", { name: "Log in" })) {
      fireEvent.click(button);
    }
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(onLogin).toHaveBeenCalledTimes(2);
    expect(onAuthAction).toHaveBeenCalledWith("register");
  });
});
