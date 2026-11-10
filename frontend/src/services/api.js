const API_BASE = import.meta.env.VITE_API_URL || "";
const TOKEN_KEY = "edugraph.access_token";

export function getToken() { return localStorage.getItem(TOKEN_KEY); }
export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

let unauthorizedHandler = null;
/**
 * Register the callback fired when an authenticated request receives a 401
 * (expired/invalid JWT). Called from AuthProvider so the UI logs the user out
 * instead of silently failing every subsequent request. Returns an unsubscribe
 * function (React effect cleanup compatible).
 */
export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
  return () => {
    if (unauthorizedHandler === handler) unauthorizedHandler = null;
  };
}

// Credential endpoints legitimately answer 401 — they never end a session.
const CREDENTIAL_PATHS = [
  "/auth/login", "/auth/register", "/auth/verify-email", "/auth/resend-verification",
];

export async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(`${API_BASE}/api${path}`, { ...options, headers });
  if (response.status === 204) return null;
  const payload = await response.json().catch(() => null);
  const emailVerificationRequired = response.status === 403
    && (payload?.detail?.error_code || payload?.error_code) === "EMAIL_NOT_VERIFIED";
  if (token && !CREDENTIAL_PATHS.includes(path) && (response.status === 401 || emailVerificationRequired)) {
    try {
      unauthorizedHandler?.();
    } catch {
      // the original error below is still thrown to the caller
    }
  }
  if (!response.ok) {
    const detail = payload?.detail;
    const error = new Error(typeof detail === "string" ? detail : detail?.detail || `Request failed (${response.status})`);
    // Attach the machine-readable fields the API error envelope carries so
    // callers can branch on status/error_code (e.g. duplicate exam submit).
    error.status = response.status;
    error.code = typeof detail === "object" ? detail?.error_code : undefined;
    throw error;
  }
  return payload;
}
export const json = (method, value) => ({ method, body: JSON.stringify(value) });
