import { afterEach, describe, expect, it, vi } from "vitest";
import { request, setToken, setUnauthorizedHandler } from "../services/api";

afterEach(() => {
  localStorage.clear();
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

function response(status, body) {
  return { status, ok: status >= 200 && status < 300, json: async () => body };
}

describe("authenticated API session handling", () => {
  it("clears an old student session when the backend requires email verification", async () => {
    const endSession = vi.fn(() => setToken(null));
    setToken("old-student-token");
    setUnauthorizedHandler(endSession);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(403, {
      detail: { detail: "Verify your email", error_code: "EMAIL_NOT_VERIFIED" },
    })));

    await expect(request("/auth/me")).rejects.toMatchObject({
      status: 403,
      code: "EMAIL_NOT_VERIFIED",
    });
    expect(endSession).toHaveBeenCalledOnce();
    expect(localStorage.getItem("edugraph.access_token")).toBeNull();
  });

  it("does not clear sessions for ordinary role or ownership denials", async () => {
    const endSession = vi.fn();
    setToken("valid-token");
    setUnauthorizedHandler(endSession);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(403, {
      detail: { detail: "Insufficient permissions", error_code: "FORBIDDEN" },
    })));

    await expect(request("/api/admin/analytics/overview")).rejects.toMatchObject({ status: 403 });
    expect(endSession).not.toHaveBeenCalled();
    expect(localStorage.getItem("edugraph.access_token")).toBe("valid-token");
  });
});
