/**
 * Minimal hash-based routing for the SPA.
 *
 * The project ships no routing dependency (see package.json), and the Vite
 * build uses relative asset URLs (`base: "./"`) so the bundle works from a
 * static host or straight from disk — places where History-API rewrites cannot
 * be assumed. Route state therefore lives in the URL fragment: `#/login?role=teacher`.
 *
 * Routes: `/` landing · `/choose-role` role selection · `/login` · `/register`
 *         `/dashboard/<student|teacher|admin>` role-verified workspaces.
 */
import { useEffect, useState } from "react";

/** Parse a raw location hash into path segments and a query string. */
export function parseHash(hash = "") {
  const raw = String(hash || "").replace(/^#/, "");
  const [pathname = "", search = ""] = raw.split("?");
  return {
    path: pathname.split("/").filter(Boolean),
    query: new URLSearchParams(search),
  };
}

/**
 * Navigate to `to` (e.g. "/login?role=teacher"). User-initiated navigation
 * pushes a history entry; guards pass `{ replace: true }` so Back cannot
 * oscillate between a blocked URL and its redirect.
 */
export function navigate(to, { replace = false } = {}) {
  const target = `#${to.startsWith("/") ? to : `/${to}`}`;
  if (window.location.hash === target) return;
  if (replace) window.location.replace(target);
  else window.location.hash = target;
}

/** Current route; re-renders the component on hash navigation (incl. Back/Forward). */
export function useHashRoute() {
  const [route, setRoute] = useState(() => parseHash(window.location.hash));
  useEffect(() => {
    const onChange = () => setRoute(parseHash(window.location.hash));
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}
